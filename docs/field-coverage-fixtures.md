# Field coverage fixtures

These are deliberately specified synthetic input and reply contracts. Each
scenario uses the existing [v1 format](../SPEC.md) and CAN framing conventions
documented in the [report fixtures](report-fixtures.md). All can be
loaded by name in Swift and Python. Hardware evidence requires a real adapter
and vehicle.

Payloads, addresses and values were authored for these cases. The scenarios
contain no VIN, calibration identifier or captured vehicle stream. In the
tables, `\r` represents one carriage return. Multiple CAN lines are separated
by one carriage return, and each exchange ends with `\r\r>`. The transient
sample gap table shows full replies. The other tables show reply lines.

## Advertised PID with a missing responder

Scenario [can_advertised_pid_missing_ecu](../scenarios/can_advertised_pid_missing_ecu.scenario.json).

| Request | CAN reply lines in order | Consumer expectation |
| --- | --- | --- |
| `0100` | `7E8 06 41 00 00 18 00 00`, `7EA 06 41 00 00 18 00 00` | Both ECUs set the bits for PIDs 0C and 0D. |
| `010C` | `7E8 04 41 0C 10 00` | ECU 7E8 has 1024 rpm (0x1000 divided by 4). The prompt arrives without a reply from the also-advertised 7EA. Preserve the good value and the distinct missing reply. |
| `010D` | `7E8 03 41 0D 00`, `7EA 03 41 0D 00` | Both ECUs explicitly return 0 km/h. These zero samples are valid. |

## Drive-cycle reply with a missing since-reset baseline

Scenario [can_readiness_missing_baseline](../scenarios/can_readiness_missing_baseline.scenario.json).

| Request | CAN reply lines in order | Consumer expectation |
| --- | --- | --- |
| `0100` | `7E8 06 41 00 80 00 00 01`, `7EA 06 41 00 80 00 00 01` | Both ECUs advertise PID 01 and the next support page. |
| `0101` | `7E8 06 41 01 00 07 01 01` | Keep the since-reset status for 7E8. The prompt ends the exchange without 7EA's baseline. |
| `0120` | `7E8 06 41 20 00 00 00 01`, `7EA 06 41 20 00 00 00 01` | Both ECUs advertise the PID 40 support page. |
| `0140` | `7E8 06 41 40 80 00 00 00`, `7EA 06 41 40 80 00 00 00` | Both ECUs advertise PID 41. |
| `0141` | `7E8 06 41 41 00 07 01 00`, `7EA 06 41 41 00 07 01 00` | Both ECUs send the same drive-cycle payload. Only 7E8 has a matching baseline. Consumers that correlate these scopes should retain 7E8's drive-cycle status and leave 7EA's scope unverified. |

The two byte-identical PID 41 payloads isolate source attribution. Verify each
address separately and keep since-reset and current drive-cycle status distinct.

## Mixed Mode 06 coverage

Scenario [can_mode06_mixed_coverage](../scenarios/can_mode06_mixed_coverage.scenario.json).

| Request | Reply lines in order | Consumer expectation |
| --- | --- | --- |
| `0100` | `7E8 06 41 00 00 10 00 00`, `7EA 06 41 00 00 10 00 00` | Both ECUs answer capability discovery and advertise RPM. |
| `010C` | `7E8 04 41 0C 10 00`, `7EA 04 41 0C 00 00` | RPM is available from each ECU. The values are 1024 rpm and 0 rpm, respectively. |
| `0600` | `7E8 06 46 00 C0 00 00 00`, `7EA 06 46 00 A0 00 00 00` | ECU 7E8 advertises MIDs 01 and 02. ECU 7EA advertises MIDs 01 and 03. |
| `0601` | `7E8 10 0A 46 01 10 8C FF E7`, `7EA 10 0A 46 01 20 FE 12 34`, `7E8 21 FF 9C 00 64 00 00 00`, `7EA 21 00 00 FF FF 00 00 00` | Each first frame declares 10 payload bytes. Reassemble by ECU, ending before the three pad bytes. The 7E8 record is MID 01/TID 10. Signed counts −25, −100 and +100 are −0.25 V, −1.00 V and +1.00 V using the 0.01 V step for scaling 8C from the report fixture. The 7EA record is MID 01/TID 20 with scaling FE, which this contract leaves opaque. Its engineering value, unit and grade are unspecified. |
| `0602` | `NO DATA` | The adapter returns a prompt with no monitor data. ECU 7E8 advertised MID 02, so this is a gap in that advertised scope. |
| `0603` | `7EA 03 7F 06 12` | ECU 7EA returns a negative reply with code 12. Preserve the source and negative outcome separately from MID 02 silence and the completed MID 01 records. |

## Transient live sample gap

Scenario [can_live_sample_gap](../scenarios/can_live_sample_gap.scenario.json).

| Request on one connection | Full reply | Consumer expectation |
| --- | --- | --- |
| `0100` | `7E8 06 41 00 00 18 00 00\r\r>` | ECU 7E8 advertises RPM and speed. |
| First `010C` | `7E8 04 41 0C 00 00\r\r>` | A genuine zero-RPM measurement. |
| Second `010C` | `NO DATA\r\r>` | One missing sample. The prompt completes the exchange and the connection stays open. |
| `010D` during the RPM gap | `7E8 03 41 0D 00\r\r>` | Unrelated speed still succeeds at zero. |
| Third and later `010C` | `7E8 04 41 0C 0E 10\r\r>` | Fresh 900 rpm (0x0E10 divided by 4). In a chart, show the gap between the two valid samples. |

The gap depends on request order. The Swift and Python unit tests assert literal
replies. The conformance runner checks the ordered conversation against both TCP
engines. Consumer tests should separately assert status, units, source
attribution and chart behavior.

## Adapter responds, vehicle silent

[can_vehicle_unavailable](../scenarios/can_vehicle_unavailable.scenario.json)
answers adapter setup, including an echoed reset, but every `0100` returns
`NO DATA\r\r>`. No vehicle capability, speed, or code status is known.
A new connection repeats the same condition. Use this case to check the
recovery screen without unplugging hardware. A responsive adapter alone
cannot establish a working vehicle session.

## Stored code available on a second read

[can_codes_recheck](../scenarios/can_codes_recheck.scenario.json) uses one
connection. ECU 7E8 advertises speed. An explicit speed of zero is a real
sample. It does not establish that the vehicle is parked.

| Request | Reply before the prompt | Expected interpretation |
| --- | --- | --- |
| First `03` | `NO DATA` | Stored codes unknown |
| `07` and `0A` | `7E8 02 47 00` and `7E8 02 4A 00` | Pending and permanent each explicitly empty |
| Second and later `03` | `7E8 04 43 01 03 01` | One stored P0301 from 7E8 |

Keep the first result incomplete. An explicit second read on the same
connection recovers the code. The script advances per request, so a client
that retries internally can consume the second reply. A fresh connection
starts at the gap again. A single scan summary would conflate the two reads.
