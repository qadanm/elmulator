"""Independent byte vectors, fleet inventory and executable v1 replay."""
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from elmulator import fleet
from elmulator.cli import main
from elmulator.server import EngineState, Scenario
from elmulator.validate import validate


class FleetTests(unittest.TestCase):
    def test_full_grid_round_trips_without_defaults(self):
        options = SimpleNamespace(seed=0, echo="scenario", latency_ms=0, split=None, jitter_ms=0)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "all"
            self.assertEqual(fleet.export(out), 1024)
            index = json.loads((out / "fleet.json").read_text())
            self.assertEqual(index["schema"], "elmulator.fleet.v1")
            self.assertTrue(index["synthetic"])
            cases = index["cases"]
            self.assertEqual(len(set(c["id"] for c in cases)), 1024)
            self.assertEqual({(c["vehicle"], c["reader"]) for c in cases if not c["fault"]},
                             set(itertools.product(fleet.VEHICLES, fleet.READERS)))
            self.assertEqual({c["fault"] for c in cases if c["fault"]}, set(fleet.CHALLENGES))
            for case in cases:
                path = out / (case["id"] + ".scenario.json")
                self.assertEqual(validate(path), [])
                scenario = Scenario.from_path(path)
                engine = EngineState(scenario, options)
                for cmd in scenario.commands:
                    request = cmd["request"]
                    label = f"{path.name} {request}"
                    self.assertRegex(request, r"^(AT(Z|E0|L0|S0|H1|SP0|DPN)|(01|02|03|06|07|09|0A|19|22)[0-9A-F]*)$")
                    pieces, ms, action, matched = engine.plan(" " + request.lower() + "\r")
                    self.assertEqual(matched, request, label)
                    self.assertEqual(ms, cmd.get("delay_ms", 0), label)
                    self.assertEqual(action, cmd.get("post_action", "none"), label)
                    prefix = request + "\r" if cmd.get("echo") else ""
                    self.assertEqual("".join(pieces), prefix + "".join(cmd["response_chunks"]), label)
                    self.assertTrue(all(len(p) <= scenario.stream_split_bytes for p in pieces), label)
                self.assertIsNone(engine.plan("ATUNLISTED")[-1])

    def test_crlf_boundaries_are_byte_exact(self):
        scenario, _ = fleet.build("p1_cold", "ffe0_fragmented")
        options = SimpleNamespace(seed=0, echo="scenario", latency_ms=0, split=None, jitter_ms=0)
        engine = EngineState(Scenario(scenario), options)
        self.assertEqual(engine.plan("ate0")[0], ["ATE", "0\r", "OK\r", "\n", "\r\n>"])

    def test_independent_vectors(self):
        # CRC check value, additive checksum, bitmap and ISO-TP segment boundary.
        self.assertEqual(fleet._j1850(b"123456789"), 0x4B)
        self.assertEqual(fleet._legacy(3, 0x10, bytes.fromhex("410C1AF8")), bytes.fromhex("486B10410C1AF822"))
        self.assertEqual(fleet._bitmap([1, 12, 13, 32]), bytes.fromhex("80180001"))
        self.assertEqual(fleet._isotp(bytes(range(8))),
                         [bytes.fromhex("1008000102030405"), bytes.fromhex("210607")])
        scenario, meta = fleet.build("p6_multiple", "fff0_spaced")
        self.assertEqual(meta["facts"]["stored"], ["P0302", "P0135", "P0420", "U0100"])
        self.assertEqual(next(c["response_chunks"] for c in scenario["commands"] if c["request"] == "03"),
                         ["7E8 10 0A 43 04 03 02 01 35\r", "7E8 21 04 20 C1 00 AA AA AA\r", "\r>"])
        scenario, meta = fleet.build("uds7_diesel", "nordic_compact")
        self.assertEqual(meta["facts"]["rpm"], 2104)
        self.assertEqual(next(c["response_chunks"] for c in scenario["commands"] if c["request"] == "22F40C"),
                         ["18DAF110037F2278\r", "18DAF1100562F40C20E0\r", "\r>"])

    def test_faults_leave_truth_intact_and_change_the_intended_request(self):
        for name, (car, reader, request) in fleet.CHALLENGES.items():
            clean, baseline = fleet.build(car, reader)
            damaged, case = next(fleet.cases(fault=name))
            self.assertEqual(case["facts"], baseline["facts"], name)
            self.assertEqual(damaged["expected_scan_summary"], {})
            self.assertNotEqual([c for c in clean["commands"] if c["request"] == request],
                                [c for c in damaged["commands"] if c["request"] == request], name)
        for s, m in fleet.cases(vehicle="p6_intermittent"):
            self.assertNotIn("pending_codes", s["expected_scan_summary"])
            self.assertTrue(m["facts"]["gap"])

    def test_reproduce_one_case_and_protect_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "one"
            self.assertEqual(main(["fleet", str(out), "--reader", "ffe0_compact", "--vehicle", "p2_cold"]), 0)
            with self.assertRaises(FileExistsError):
                fleet.export(out)
            with self.assertRaises(ValueError):
                fleet.export(out.parent / "mixed", reader="fff0_spaced", fault="lost_link")
            selected, _ = fleet.build("p2_cold", "ffe0_compact")
            self.assertEqual(json.loads((out / "p2_cold_ffe0_compact.scenario.json").read_text()), selected)
            self.assertEqual(len(list(out.glob("*.scenario.json"))), 1)

