# Synthetic reader and vehicle fleet

Generate repeatable version 1 conversations from an independent set of vehicle facts. A fresh directory keeps earlier runs intact. No hardware or network is required to generate the files.

```sh
export PYTHONPATH=python/src
python3 -m elmulator fleet /tmp/elm-fleet
python3 -m elmulator fleet /tmp/elm-single --vehicle uds7_diesel --reader fff0_spaced
python3 -m elmulator fleet /tmp/elm-link --fault lost_link
python3 -m elmulator serve /tmp/elm-single/uds7_diesel_fff0_spaced.scenario.json
```

Use `fleet --help` for the selectors. One reader or one vehicle filters the grid. A fault selects one fixed pairing. On a Mac, the corresponding peripheral command for the example is `swift run elmulator-ble --profile fff0 --scenario /tmp/elm-single/uds7_diesel_fff0_spaced.scenario.json`. The peripheral uses its own supported characteristic properties. TCP has no GATT layer.

## What varies

- The 12 reader configurations cross FFE0, FFF0, 18F0 and Nordic UART layouts with three serial behaviors. Compact replies split at 20 bytes, spaced padded replies at seven and CRLF replies at three. Some readers reject optional formatting commands. The index specifies write acknowledgements and notification versus indication for a simulated central to exercise.
- The 84 vehicle profiles include 20 on J1850 PWM/VPW, ISO 9141 and two KWP initializations, 36 on classic OBD over 11/29-bit CAN at two nominal speeds, and 28 on OBDonUDS. Bus identifiers simulate the adapter's selected protocol. There is no electrical bus, arbitration or measured bit rate.
- Operating conditions include cold start, lean running, two responders, sparse data, warm idle, diesel, engine-off motion, multiple codes and an intermittently silent responder. Some older protocol combinations omit newer features. ECU identifiers, calibration strings, codes, measurements and identifiers are synthetic. These are 1,008 combinations of behaviors, with no claim about market share, specific models, brands or certification.
- Sixteen extra cases isolate setup rejection, absent replies, integrity errors, stale bytes, incorrect identifiers or status, partial replies, delay, disconnection and recovery. An injected error leaves the underlying car facts intact. Delay applies to the first piece in the response. The scenarios script request queues, so create a fresh engine for each session.

## How to evaluate a client

Read `fleet.json` (schema `elmulator.fleet.v1`) separately from the wire files. Load each `<id>.scenario.json` into a new engine. Feed the engine the client's actual requests, record unmatched requests, deliver each piece independently and honor termination. Compare observations by ECU with `facts`. A missing optional observation has no numeric value. An interrupted scan, a missing responder or an invalid code payload cannot establish a clean scan. The next RPM query exercises changing data. A reader may observe only a subset of the underlying facts after a fault.

The Python tests validate every file, replay every declared command and check literal byte vectors. The default conformance run also exercises 13 generated conversations through separate TCP processes, covering the protocol variants and reader presets. Run only the sample with `PYTHONPATH=python/src python3 conformance/run_conformance.py --fleet-only --swift-bin .build/debug/elmulator-tcp`. Omit the binary for Python determinism. These are software tests. Use a reference source or a physical adapter for claims about radio behavior, firmware, link timing or a particular vehicle.

## References

The [ELM327 data sheet](https://www.elmelectronics.com/wp-content/uploads/2016/07/ELM327DSH.pdf) describes protocol selection, headers and formatting. See also [ISO-TP framing](https://docs.kernel.org/networking/iso15765-2.html) and the [SAE J1979-2 scope](https://saemobilus.sae.org/standards/j1979-2_202604-e-e-diagnostic-test-modes-obdonuds). Values and fault conditions are deliberately authored test inputs, independent of any client decoder.
