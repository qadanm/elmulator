"""Generate reproducible, synthetic reader/vehicle conversations in scenario v1.

The facts below describe the simulated car before serialization. No OBD decoder
or client implementation is used to calculate expected observations.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Vehicle:
    key: str
    rpm: int
    speed: int
    coolant: int
    stored: tuple = ()
    pending: tuple = ()
    permanent: tuple = ()
    companion: bool = False
    extended: bool = False
    diesel: bool = False
    identification: bool = True


# Codes are explicit pairs (display identifier, three bytes). The third byte is
# meaningful only for second-generation vehicles. No OEM definitions are used.
LEAN = ("P0171", "017100")
MISFIRE = ("P0302", "030201")
CATALYST = ("P0420", "042000")
BOOST = ("P0299", "029900")
SENSOR = ("P0135", "013511")
PRESSURE = ("P0087", "008700")
COMMUNICATION = ("U0100", "C10000")

CARS = (
    Vehicle("cold", 1190, 0, -12, identification=False),
    Vehicle("lean", 824, 0, 91, (LEAN,), (MISFIRE,)),
    Vehicle("twin", 1760, 56, 87, (CATALYST,), companion=True),
    Vehicle("sparse", 0, 0, 19, identification=False),
    Vehicle("ready", 697, 0, 96, extended=True),
    Vehicle("diesel", 2104, 82, 85, (BOOST,), (PRESSURE,), (BOOST,), extended=True, diesel=True),
    Vehicle("hybrid", 0, 38, 68, companion=True, extended=True),
    Vehicle("multiple", 2375, 103, 102, (MISFIRE, SENSOR, CATALYST, COMMUNICATION), (LEAN,),
            (CATALYST,), extended=True),
    Vehicle("intermittent", 1731, 44, 84, companion=True, extended=True),
)
LAYOUTS = ("ffe0", "fff0", "18f0", "nordic")


@dataclass(frozen=True)
class Serial:
    key: str
    banner: str
    chunk: int
    space: bool
    linefeeds: bool
    padded: bool
    acknowledged: bool
    indicate: bool


SERIAL = (
    Serial("compact", "ELM327 v2.3", 20, False, False, False, False, False),
    Serial("spaced", "ELM327 v1.5", 7, True, False, True, True, False),
    Serial("fragmented", "ELM327 v1.4b", 3, True, True, False, False, True),
)
READERS = {f"{layout}_{mode.key}": (layout, mode) for layout in LAYOUTS for mode in SERIAL}

# Legacy ELM protocol numbers 1..5, classic CAN 6..9, and UDS on each CAN bus.
# Only plausible subsets of records are included on older buses.
VEHICLES = {}
for _bus in range(1, 10):
    for _car in CARS:
        if _bus > 5 or _car.key in ("cold", "lean", "twin", "sparse"):
            VEHICLES[f"p{_bus}_{_car.key}"] = (_bus, False, _car)
        if _bus > 5 and _car.key not in ("cold", "sparse"):
            VEHICLES[f"uds{_bus}_{_car.key}"] = (_bus, True, _car)


def _bitmap(ids, base=0):
    """The high bit names base+1, the low bit names base+32."""
    assert all(base < item <= base + 32 for item in ids)
    return sum(1 << (32 + base - item) for item in set(ids)).to_bytes(4, "big")


def _j1850(data):
    # Polynomial long division, independently checkable against CRC-8/SAE-J1850.
    bits = (int.from_bytes(data, "big") ^ (0xFF << (8 * (len(data) - 1)))) << 8
    while bits > 0xFF:
        bits ^= 0x11D << (bits.bit_length() - 9)
    return bits ^ 0xFF


def _legacy(bus, ecu, payload):
    if not 1 <= len(payload) <= 7:
        raise ValueError("Legacy packet payload outside 1..7 bytes")
    if bus in (1, 2, 3):
        header = bytes((0x41 if bus == 1 else 0x48, 0x6B, ecu))
    else:
        header = bytes((0x80 + len(payload), 0xF1, ecu))
    body = header + payload
    check = _j1850(body) if bus in (1, 2) else sum(body) % 256
    return body + bytes([check])


def _isotp(payload):
    if len(payload) <= 7:
        return [bytes([len(payload)]) + payload]
    frames = [(0x1000 + len(payload)).to_bytes(2, "big") + payload[:6]]
    for seq, start in enumerate(range(6, len(payload), 7), 1):
        frames.append(bytes([0x20 | (seq % 16)]) + payload[start:start + 7])
    return frames


def _address(bus, peer=False):
    if bus <= 5:
        return 0x18 if peer else 0x10
    if bus in (6, 8):
        return 0x7EA if peer else 0x7E8
    return 0x18DAF118 if peer else 0x18DAF110


class _Writer:
    def __init__(self, bus, uds, mode):
        self.bus, self.uds, self.mode = bus, uds, mode
        self.legacy = bus <= 5
        self.commands = []

    def emit(self, request, lines, *, echo=False, delay=0):
        eol = "\r\n" if self.mode.linefeeds else "\r"
        self.commands.append({
            "request": request, "response_chunks": [row + eol for row in lines] + [eol + ">"],
            "echo": echo, "delay_ms": delay,
        })

    def rows(self, payload, peer=False):
        ecu = _address(self.bus, peer)
        sep = " " if self.mode.space else ""
        if self.legacy:
            return [_legacy(self.bus, ecu, payload).hex(" ").replace(" ", sep).upper()]
        address = f"{ecu:X}"
        if len(address) == 8 and self.mode.space:
            address = bytes.fromhex(address).hex(" ").upper()
        result = []
        for frame in _isotp(payload):
            if self.mode.padded:
                frame = frame.ljust(8, b"\xAA")
            data = frame.hex(" ").replace(" ", sep).upper()
            result.append(address + sep + data)
        return result

    def live(self, pid, value, peer=None, *, initial=False, pending=False):
        req = f"22F4{pid:02X}" if self.uds else f"01{pid:02X}"
        prefix = bytes.fromhex(("62F4" if self.uds else "41") + f"{pid:02X}")
        rows = []
        if initial and not self.uds:
            rows.append("BUS INIT: OK" if self.bus in (3, 4, 5) else "SEARCHING...")
        if pending:
            rows += self.rows(bytes([0x7F, 0x22 if self.uds else 1, 0x78]))
        if peer is not None:
            rows += self.rows(prefix + peer, True)
        rows += self.rows(prefix + value)
        self.emit(req, rows)

    def trouble(self, kind, records, companion, gap):
        if self.legacy and kind == "permanent":
            self.emit("0A", ["NO DATA"])
            return
        if self.uds:
            request = {"stored": "1942330802", "pending": "1942330402", "permanent": "195533"}[kind]
            status = {"stored": 8, "pending": 4, "permanent": 0}[kind]
            start = bytes.fromhex("595533FF04" if kind == "permanent" else "594233FF0204")
            severity = b"" if kind == "permanent" else b"\x02"
            payload = b"".join(severity + bytes.fromhex(raw) + bytes([status]) for _, raw in records)
            rows = self.rows(start + payload)
            if companion and not gap:
                rows = self.rows(start, True) + rows
        else:
            request = {"stored": "03", "pending": "07", "permanent": "0A"}[kind]
            sid = bytes([0x40 + int(request, 16)])
            codes = b"".join(bytes.fromhex(raw[:4]) for _, raw in records)
            if self.legacy:
                rows = []
                for start in range(0, max(1, len(codes)), 6):
                    rows += self.rows(sid + codes[start:start + 6].ljust(6, b"\0"))
                empty = sid + bytes(6)
            else:
                rows = self.rows(sid + bytes([len(records)]) + codes)
                empty = sid + b"\0"
            if companion and not gap:
                rows += self.rows(empty, True)
        self.emit(request, rows)

    def info(self, item, data):
        req = ("22F8" if self.uds else "09") + f"{item:02X}"
        if self.uds:
            lines = self.rows(bytes([0x62, 0xF8, item]) + data)
        elif self.legacy:
            if item == 2:
                data = bytes(3) + data
            lines = []
            for index in range(0, len(data), 4):
                lines += self.rows(bytes([0x49, item, index // 4 + 1]) + data[index:index + 4])
        else:
            lines = self.rows(bytes([0x49, item, 1]) + data)
        self.emit(req, lines)

    def freeze_and_monitors(self, car):
        if self.uds:
            for _, dtc in car.stored:
                for number, rpm in ((0, 1500), (0xF0, 1800)):
                    header = bytes.fromhex("5904" + dtc + "08") + bytes([number, 1, 0xF4, 0x0C])
                    self.emit(f"1904{dtc}{number:02X}", self.rows(header + (4 * rpm).to_bytes(2, "big")))
            records = self.rows(bytes.fromhex("591AFF9201710000"))
            if car.companion:
                records += self.rows(bytes.fromhex("591AFF92"), True)
            self.emit("191A92", records)
            # Opaque bytes. They carry no claim about a test limit or a passing grade.
            self.emit("190601710092", self.rows(bytes.fromhex("590601710000921234")))
            return
        if car.key == "sparse":
            self.emit("020000", ["NO DATA"])
            self.emit("0600", ["NO DATA"])
            return
        page = self.rows(bytes.fromhex("420000") + _bitmap([2, 12] if car.stored else [2]))
        monitors = self.rows(bytes.fromhex("4600") + _bitmap([1]))
        if car.companion:
            page += self.rows(bytes.fromhex("42000000000000"), True)
            monitors += self.rows(bytes.fromhex("460000000000"), True)
        self.emit("020000", page)
        cause = bytes.fromhex(car.stored[0][1][:4]) if car.stored else bytes(2)
        self.emit("020200", self.rows(bytes.fromhex("420200") + cause))
        if car.stored:
            self.emit("020C00", self.rows(bytes.fromhex("420C001770")))
        self.emit("0600", monitors)
        payload = "460180006400C8" if self.legacy else "4601808CFFFFFE0C01F4"
        self.emit("0601", self.rows(bytes.fromhex(payload)))


def _identifier(uds, pair):
    return pair[0] + ("-" + pair[1][-2:] if uds else "")


def _vehicle(writer, car, number):
    """Return client-independent facts while building the scripted command queues."""
    bus, uds, mode = writer.bus, writer.uds, writer.mode
    dual = car.companion
    gap = car.key == "intermittent"
    sparse = car.key == "sparse"
    vin = f"SYNTH{number:012d}" if car.identification else None
    # A gateway and engine can use different reporting intervals.
    companion_rpm = max(0, car.rpm - 25)
    writer.emit("ATZ", [mode.banner], echo=True)
    writer.emit("ATE0", ["OK"], echo=mode.space)
    writer.emit("ATL0", ["?" if mode.linefeeds else "OK"])
    writer.emit("ATS0", ["?" if mode.space else "OK"])
    writer.emit("ATH1", ["OK"])
    writer.emit("ATSP0", ["OK"])
    if uds:
        if mode.key == "spaced":
            writer.emit("0100", writer.rows(bytes.fromhex("7F0111")))
        else:
            writer.emit("0100", ["SEARCHING...", "NO DATA"])
        identity = writer.rows(bytes.fromhex("62F81001"))
        if dual:
            identity += writer.rows(bytes.fromhex("62F81001"), True)
        writer.emit("22F810", identity)
    ids = [1, 12, 13]
    if not sparse:
        ids.extend([5, 15])
    if car.extended:
        ids.extend([4, 11, 31, 32])
    writer.live(0, _bitmap(ids), _bitmap([12, 13]) if dual else None, initial=True)
    writer.emit("ATDPN", [f"A{bus}" if not mode.linefeeds else str(bus)])
    for kind in ("stored", "pending", "permanent"):
        writer.trouble(kind, getattr(car, kind), dual, gap and kind == "pending")

    if vin:
        writer.info(2, vin.encode("ascii"))
    else:
        writer.emit("0902", ["NO DATA"])
    mil = bool(car.stored)
    readiness = bytes([len(car.stored) | (0x80 if mil else 0),
                       15 if car.diesel else 7, 0xA1 if car.diesel else 0x65, 0 if car.key == "ready" else 1])
    writer.live(1, readiness)
    if car.extended:
        writer.live(32, _bitmap([47, 51, 64], 32))
        writer.live(64, _bitmap([65, 66, 70], 64))
        writer.live(65, bytes([0]) + readiness[1:])

    # Live data changes after the initial snapshot. A gap is never a measured zero.
    for sample in (car.rpm, car.rpm + 125):
        writer.live(12, (4 * sample).to_bytes(2, "big"),
                    (4 * companion_rpm).to_bytes(2, "big") if dual else None,
                    pending=car.diesel and sample == car.rpm)
    writer.live(13, bytes([car.speed]), bytes([car.speed]) if dual and not gap else None)
    if not sparse:
        writer.live(5, bytes([car.coolant + 40]))
        writer.live(15, bytes([55]))
    if car.extended:
        writer.live(4, bytes([51]))
        writer.live(11, bytes([120 if car.diesel else 55]))
        writer.live(31, bytes.fromhex("012C"))
        writer.live(47, bytes([153]))
        writer.live(51, bytes([99]))
        writer.live(66, bytes.fromhex("36B0"))
        writer.live(70, bytes([62]))

    writer.freeze_and_monitors(car)
    if vin:
        info_page = _bitmap([2, 4, 6])
        prefix = bytes.fromhex("62F800" if uds else "4900")
        rows = writer.rows(prefix + info_page)
        if dual:
            rows += writer.rows(prefix + bytes(4), True)
        writer.emit("22F800" if uds else "0900", rows)
        writer.info(4, b"SYNTH-CAL-01".ljust(16, b"\x00"))
        writer.info(6, bytes.fromhex("1234ABCD"))
    else:
        writer.emit("0900", ["NO DATA"])

    facts = {
        "bus": bus, "uds": uds, "pattern": car.key, "ecu": _address(bus),
        "peer": _address(bus, True) if dual else None, "peerRPM": companion_rpm if dual else None,
        "rpm": car.rpm, "nextRPM": car.rpm + 125, "speed": car.speed,
        "coolant": None if sparse else car.coolant, "extended": car.extended,
        "diesel": car.diesel, "vin": vin, "gap": gap, "mil": mil,
        "stored": [_identifier(uds, code) for code in car.stored],
        "pending": [_identifier(uds, code) for code in car.pending],
        "permanent": None if writer.legacy else [_identifier(uds, code) for code in car.permanent],
    }
    return facts


# Each challenge changes one thing. Preserve the underlying vehicle facts so a client
# can check which observations may still be trusted after an interruption.
CHALLENGES = {
    "no_vehicle": ("p6_ready", "fff0_compact", "0100"),
    "headers_refused": ("p6_ready", "ffe0_spaced", "ATH1"),
    "bad_crc": ("p2_lean", "18f0_compact", "0100"),
    "bad_checksum": ("p3_cold", "fff0_spaced", "0100"),
    "wrong_kwp_length": ("p5_lean", "nordic_compact", "0100"),
    "unknown_protocol": ("p6_ready", "fff0_spaced", "ATDPN"),
    "wrong_identity": ("uds7_ready", "ffe0_compact", "22F810"),
    "wrong_did": ("uds6_ready", "nordic_spaced", "22F810"),
    "double_prompt": ("p6_ready", "ffe0_compact", "0100"),
    "setup_stall": ("p6_ready", "18f0_compact", "ATH1"),
    "lost_link": ("p6_lean", "nordic_spaced", "010C"),
    "damaged_vin": ("p7_lean", "18f0_compact", "0902"),
    "wrong_status": ("uds6_lean", "fff0_compact", "1942330802"),
    "mixed_codes": ("p6_twin", "ffe0_fragmented", "03"),
    "slow_pending": ("uds9_diesel", "18f0_spaced", "22F40C"),
    "live_recovery": ("p6_ready", "fff0_fragmented", "010C"),
}


def _inject(writer, fault):
    request = CHALLENGES[fault][2]
    command = next(c for c in writer.commands if c["request"] == request)
    parts = command["response_chunks"]
    if fault == "no_vehicle":
        command["response_chunks"] = ["UNABLE TO CONNECT\r>"]
        writer.emit("22F810", ["NO DATA"])
    elif fault == "headers_refused":
        command["response_chunks"] = ["?\r>"]
    elif fault in ("bad_crc", "bad_checksum", "wrong_kwp_length"):
        frame = bytearray.fromhex(parts[-2])
        if fault == "wrong_kwp_length":
            frame[0] -= 1
            frame[-1] = sum(frame[:-1]) % 256
        else:
            frame[-1] ^= 1
        parts[-2] = frame.hex(" ").replace(" ", " " if writer.mode.space else "").upper() + "\r"
    elif fault == "unknown_protocol":
        command["response_chunks"] = ["AA\r>"]
    elif fault == "wrong_identity":
        parts[0] = "18DAF1100462F81002\r"
    elif fault == "wrong_did":
        parts[0] = "7E8 04 62 F8 11 01\r"
    elif fault == "double_prompt":
        command["response_chunks"] = ["7E8 06 41 00 80 10 00 00\r>STALE>"]
    elif fault in ("lost_link", "setup_stall"):
        command.update(response_chunks=[], prompt=False, post_action="stall" if fault == "setup_stall" else "disconnect")
    elif fault == "damaged_vin":
        parts[1] = parts[1][:8] + "23" + parts[1][10:]
    elif fault == "wrong_status":
        parts[1] = "7E8210201710004\r"
    elif fault == "mixed_codes":
        parts[1] = "7EA 04 43 01 00 00\r"
    elif fault == "slow_pending":
        command["delay_ms"] = 65
    elif fault == "live_recovery":
        index = writer.commands.index(command)
        writer.commands.insert(index + 1, {"request": request, "response_chunks": ["NO DATA\r>"]})


def build(vehicle, reader, fault=None):
    """Return (portable v1 scenario, independent physical facts and transport settings)."""
    if fault and CHALLENGES[fault][:2] != (vehicle, reader):
        raise ValueError("Fault requires the configured reader and vehicle")
    bus, uds, car = VEHICLES[vehicle]
    layout, mode = READERS[reader]
    writer = _Writer(bus, uds, mode)
    facts = _vehicle(writer, car, list(VEHICLES).index(vehicle) + 1)
    if fault:
        _inject(writer, fault)
    summary = {}
    if not fault:
        summary.update(stored_codes=facts["stored"], mil_reported_on=facts["mil"],
                       vin_reported=facts["vin"] is not None)
        if not facts["gap"]:
            summary["pending_codes"] = facts["pending"]
        if not writer.legacy:
            summary["permanent_codes"] = facts["permanent"]
    key = f"fault_{fault}" if fault else f"{vehicle}_{reader}"
    scenario = {
        "schema_version": "obd2.sim_scenario.v1", "synthetic": True,
        "scenario_id": key, "description": f"Synthetic {vehicle} with {reader}, {fault or 'normal conversation'}.",
        "adapter_profile": layout, "stream_split_bytes": mode.chunk,
        "defaults": {"at_response": "?\r>", "obd_response": "NO DATA\r>"},
        "commands": writer.commands, "expected_scan_summary": summary,
        "warnings": [f"Injected condition: {fault}"] if fault else [],
    }
    return scenario, {
        "id": key, "reader": reader, "vehicle": vehicle, "layout": layout,
        "acknowledged": mode.acknowledged, "indicate": mode.indicate,
        "fault": fault, "facts": facts,
    }


def cases(*, reader=None, vehicle=None, fault=None):
    if fault:
        if reader or vehicle:
            raise ValueError("Choose a fault or a reader/vehicle selection")
        yield build(*CHALLENGES[fault][:2], fault)
        return
    for car in ([vehicle] if vehicle else VEHICLES):
        for adapter in ([reader] if reader else READERS):
            yield build(car, adapter)
    if not reader and not vehicle:
        for key in CHALLENGES:
            yield build(*CHALLENGES[key][:2], key)


def export(destination, **selection):
    """Write into a fresh directory. The index is published last."""
    output = Path(destination)
    if selection.get("fault") and (selection.get("reader") or selection.get("vehicle")):
        raise ValueError("Choose a fault or a reader/vehicle selection")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for scenario, metadata in cases(**selection):
        (output / (metadata["id"] + ".scenario.json")).write_text(
            json.dumps(scenario, separators=(",", ":")) + "\n", encoding="utf-8"
        )
        records.append(metadata)
    index = {"schema": "elmulator.fleet.v1", "synthetic": True, "cases": records}
    (output / "fleet.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return len(records)

