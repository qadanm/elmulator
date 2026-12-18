# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project aims
to follow semantic versioning.

## [Unreleased]

### Added
- Two [recovery cases](docs/field-coverage-fixtures.md#adapter-responds-vehicle-silent) for a responsive adapter with no vehicle data and a missing stored-code reply that resolves on a second read.
- Six bundled synthetic CAN clear-outcome scenarios for two-ECU acknowledgment, final negative response, lost acknowledgment, silence, partial acknowledgment, and pending without a final reply. The success transcript includes stored and pending readback, readiness changes, and permanent-code retention. See [the wire expectations](docs/clear-outcome-fixtures.md).
- Three bundled synthetic CAN cases cover a missing advertised PID responder, mixed Mode 06 coverage, and a transient live sample gap. Swift and Python assert the same literal replies. See [the wire expectations](docs/field-coverage-fixtures.md).
- A bundled readiness correlation scenario sends PID 41 replies from two ECUs after only one returned its PID 01 baseline. See [the wire expectations](docs/field-coverage-fixtures.md#drive-cycle-reply-with-a-missing-since-reset-baseline).
- A bundled 29-bit CAN report scenario covers two full ECU addresses, incomplete pending-code coverage, genuine zero readings and interleaved ISO-TP replies. See [the wire expectations](docs/report-fixtures.md#29-bit-can-report).

## [0.4.0] - pending publication

Staged candidate. The latest published distribution and Action tag are still
0.3.3; do not update published pins until tag `v0.4.0` is published and verified.

### Added
- Reusable FFF0, FFE0 and 18F0 BLE layout presets, including one shared write/notify characteristic for FFE0 and opt-in selection in the macOS BLE CLI.
- Five synthetic full-report, multi-ECU, and link-loss scenarios.
- A downstream TCP example and a CI smoke test for the GitHub Action.
- Serialized Swift sample-client coverage for a positive `can_full_report` read and the observed `can_delayed_link_loss` failure, with disconnect and cleanup through the shared mock helper.

### Fixed
- Pass Action inputs as data to the shell, and make manual release-workflow dispatch package validation only.

### Compatibility
- Additive release. `obd2.sim_scenario.v1` is unchanged, Python still requires 3.9+, the Swift package still requires Swift 6 with macOS 14+/iOS 17+, and neither runtime gains a dependency. The release tag must match the package version as `v0.4.0`.

## [0.3.3] - 2026-11-16

### Added
- Four synthetic CAN validation fixtures: wrong service, invalid hex, truncated payload, and padded RPM. Immutable byte expectations are tested in Swift and Python and automatically included in cross-language TCP conformance. See `docs/can-validation-fixtures.md`.
- `conformance/run_conformance.py` now derives expected reply bytes and termination (prompt, stall, disconnect, skipped) independently from each scenario and checks both the Swift and Python servers against that oracle as well as byte-for-byte parity.
- Regression tests for conformance harness startup and expectation handling (silent child, premature exit, malformed announcements, healthy startup/cleanup, disconnect/stall/skip semantics, default AT-vs-OBD replies, and cursor/repeat behavior), authored-boundary framing under echo overrides, default-reply latency/jitter, Python CLI validation, and deterministic queued-reply cancellation ordering.

### Fixed
- `conformance/run_conformance.py` used a blocking `readline()` under a deadline, so a child that never wrote output could hang the suite forever. Startup now reads on a daemon thread with a bounded timeout, validates the announcement, and reaps both child processes on all success and failure paths.
- `ElmulatorMockPeripheral`: isolated Bluetooth mock sessions and awaited teardown so rapid test restarts and disconnect timeouts cannot contaminate replacement simulations.
- Swift engine: with a host echo override off (`--echo off`, `echoOverride: false`), authored `response_chunks` boundaries were computed as if the echo prefix were still present, so replies were framed at the wrong offsets. Boundaries now follow the echo setting actually in effect.
- Swift engine: unmatched (default) replies applied `--latency-ms` before every split piece instead of only the first, and never applied seeded jitter, diverging from the Python engine. Both now apply latency and jitter once, before the first piece.
- Python engine: authored `response_chunks` boundaries were ignored, so the Python server framed replies differently from Swift even though SPEC.md requires authored boundaries to be preserved. Both engines now split identically.
- `elmulator-tcp` and `elmulator-ble` crashed with a Swift runtime trap on out-of-range numeric options (`--seed -1`, `--port 70000`) and silently accepted unknown options. They now validate ranges and reject unknown flags.
- `elmulator serve` rejects out-of-range ports, negative latency/jitter/seed, and non-positive `--split` sizes with an argparse error instead of a traceback.
- `release-pypi.yml` now checks that the package version matches the release tag before publishing.

### Changed
- Updated `ios-corebluetooth-mock` dependency pin from `1.0.6` to `1.1.1`.
- Stale internal references (old `FakeELMBLEPeripheral`, `Fixtures/`, and `Docs/testing/` paths) removed from CLI help, log prefixes, and doc comments.
- Documentation: current version pins, a fixed multi-line shell example, corrected install and scenario paths, portable contributor/baseline guidance, and Python's in-process `Conversation` is now described accurately.
- Python package metadata uses an SPDX license expression, a single-sourced version, Python 3.9–3.13 classifiers, and a `test` extra.
- `Package.resolved` is tracked so Dependabot's Swift updates can open pull requests.
- CI also runs the minimum supported Python (3.9), `ruff`, and a wheel/sdist build plus smoke test.

## [0.3.2] - 2026-09-12

### Fixed
- `conformance/run_conformance.py` crashed on startup under Python 3.9 with `TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'`, a bare PEP 604 union (`str | None`) evaluated eagerly with no `from __future__ import annotations` guard. This is the same class of bug fixed in the package's `__init__.py` for 0.3.0; the conformance script was missed at the time. `requires-python = ">=3.9"` was not actually true for this entry point until now. Verified on a real Python 3.9.6 interpreter: the conformance suite, the full pytest suite, and `elmulator self-test` all pass.
- A handful of stale doc comments still referenced pre-rename Swift type names (`BLEStack`, `FakeELMScenarioEngine`) from the 0.3.0 and 0.2.0 renames.

### Changed
- Resolved a Swift 6 strict-concurrency warning in the BLE peripheral host (`elmulator-ble`) by explicitly marking a dispatched closure `@Sendable`, consistent with the type's existing `@unchecked Sendable` conformance. No behavior change.
- Disabled the repository's Wiki feature; it was enabled but had never been initialized with any content.

## [0.3.1] - 2026-07-06

### Changed
- The GitHub Action's display name is now `elmulator` (was `elmulator serve`), so the Marketplace listing and the step label in Actions logs read as the project name. No inputs or outputs changed. Pin `qadanm/elmulator@v0.3.1`, or `@v0` to track the latest 0.x.

### Docs
- Refreshed the README front page: the quickstart now leads with the in-process `Conversation` and load-by-name, and there is a dedicated GitHub Actions section.

## [0.3.0] - 2026-07-06

Developer-experience release. Everything is additive except the BLE type rename, which ships with deprecated aliases so existing code keeps compiling.

### Added
- Test client. `ElmulatorTestSupport` ships an in-process `Conversation` and a socket `Client` (Swift); the Python package adds `Conversation`, `Client`, and `serve_in_background`. Driving the emulator is a few lines instead of a hand-rolled socket loop.
- Bundled scenarios by name: `Scenario.bundled("p0420_basic")` and `Scenario.bundledNames` (Swift), `elmulator.load_bundled(...)` and `bundled_names()` (Python). Embedded in the package, so no files on disk are needed. `elmulator serve` and the new GitHub Action accept a bundled name.
- Served-conversation transcript: opt in with `EngineConfiguration.recordTranscript` and read `transcript` from the engine, `TCPServer`, `FakeCentral`, or `ElmulatorMockPeripheral`; `TranscriptEntry.debugDump()` prints a byte-level line.
- In-code scenario builders: public memberwise initializers on `Scenario`, `Command`, `Defaults`, and `ExpectedScanSummary`, plus `Scenario(id:commands:)` (Swift) and `build_scenario(...)` (Python).
- `expected_scan_summary` helper: `ExpectedScanSummary.mismatches(observed:)` (Swift) and `summary_mismatches(expected, observed)` (Python) diff a consumer-decoded scan against the scenario's expectations.
- A reusable GitHub Action (`action.yml`) that installs elmulator and serves a scenario over TCP, exposing the bound port.

### Changed
- BLE types dropped the `BLE` prefix (the `ElmulatorBLE` module already namespaces them), so they no longer collide with a consuming app's own BLE layer: `BLEStack` -> `CentralStack`, `BLEConnectionStateMachine` -> `ConnectionStateMachine`, `BLEAdapterProfile` -> `AdapterProfile`, `BLEDiscoveredPeripheral` -> `DiscoveredPeripheral`, `BLEStackEvent` -> `CentralEvent`, `BLEConnectionEvent` -> `ConnectionEvent`, `BLEConnectionAction` -> `ConnectionAction`, `BLETransportError` -> `ConnectionError`, `FakeBLEStack` -> `FakeCentral`. Deprecated typealiases keep the old names working for now.

### Fixed
- The CoreBluetooth-Mock bridge can honor per-piece reply delays (opt in with `applyDelays: true`), so timeout paths are reachable through BLE.
- `elmulator validate` with no arguments now works from a pip-installed wheel (it validates the embedded scenarios rather than a repo-root path that is not shipped).

## [0.2.0] - 2026-07-06

### Changed
- Renamed the Swift public types for a cleaner API (breaking): `FakeELMScenario` is now `Scenario`, `FakeELMScenarioEngine` is `ScenarioEngine`, `FakeELMEngineConfiguration` is `EngineConfiguration`, `FakeELMResponsePlan` is `ResponsePlan` (all in the `Elmulator` module), and `FakeELMTCPServer` is `TCPServer` (in `ElmulatorTCP`). The old names collided with a consumer that has its own `FakeELM` module and read oddly for a package called `Elmulator`. The Python API is unchanged (it already used `Scenario`). Surfaced by [#1](https://github.com/qadanm/elmulator/issues/1).

### Added
- The Python README notes `python -m elmulator` for when the console script is not on PATH. Surfaced by [#3](https://github.com/qadanm/elmulator/issues/3).

## [0.1.0] - 2026-07-05

### Added
- **iOS/Swift CI story.** `ElmulatorCoreBluetoothMock` (`ElmulatorMockPeripheral`) bridges any scenario to Nordic's CoreBluetooth-Mock, so an app's real `CBCentralManager` code can be tested against a scripted ELM327 with no radio.
- **Copy-this example** (the sample `ObdSampleClient` target + `ObdSampleClientTests`): a realistic ELM327 BLE client in pure CoreBluetooth-Mock plus a passing `swift test` suite (P0420 read, chunked-notification reassembly, malformed-input robustness).
- Guides: [testing-obd2-apps-in-ci.md](docs/testing-obd2-apps-in-ci.md) and [testing-swiftobd2.md](docs/testing-swiftobd2.md).
- CI now builds and tests the iOS example on macOS.
- Initial extraction of the OBD2 adapter emulator and CI test harness.
- `obd2.sim_scenario.v1` scenario format: prose spec (`SPEC.md`) and JSON Schema (`spec/`).
- Seven example scenarios, each a regression oracle (`scenarios/`).
- Swift package: `Elmulator` (engine), `ElmulatorTCP`, `ElmulatorBLE` (GATT profile, pure connection state machine, `BLEStack`, real CoreBluetooth central), `ElmulatorBLETestSupport` (`FakeBLEStack` in-process fake central); `elmulator-tcp` and `elmulator-ble` executables. 28 tests.
- Python package (pure stdlib): `elmulator` CLI (`serve`, `validate`, `self-test`) and library API.
- Cross-implementation conformance suite proving byte-for-byte parity between the Python and Swift servers.
- CI for Python (Ubuntu) and Swift + parity (macOS).
