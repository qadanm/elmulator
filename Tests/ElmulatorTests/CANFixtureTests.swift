import Elmulator
import Testing

@Suite("CAN validation oracle bytes")
struct CANFixtureTests {
    @Test func authoredBytesAreUnchanged() throws {
        let expectations = [
            ("can_wrong_service", "03", "7E8 04 47 01 04 20\r\r>"),
            ("can_invalid_hex", "03", "7E8 04 43 01 GG 20\r\r>"),
            ("can_truncated_payload", "03", "7E8 06 43 01 04 20\r\r>"),
            ("can_padded_rpm", "010C", "7E8 04 41 0C 1A F8 AA BB CC\r\r>")
        ]
        for (name, request, expected) in expectations {
            var engine = ScenarioEngine(scenario: try Scenario.bundled(name))
            #expect(engine.plan(for: request).joinedASCII == expected, "\(name)")
        }
    }
    @Test func invalidResultsDoNotPromiseEmptyCodes() throws {
        for name in ["can_wrong_service", "can_invalid_hex", "can_truncated_payload"] {
            let expected = try Scenario.bundled(name).expectedScanSummary
            #expect(expected.storedCodes == nil)
            #expect(expected.noStoredCodesObservation == false)
            #expect(expected.minSessionWarnings == 1)
        }
    }

    @Test func advertisedLivePIDCanReturnOnlyOneECUReply() throws {
        try assertConversation("can_advertised_pid_missing_ecu", [
            ("0100", "7E8 06 41 00 00 18 00 00\r7EA 06 41 00 00 18 00 00\r\r>"),
            ("010C", "7E8 04 41 0C 10 00\r\r>"),
            ("010D", "7E8 03 41 0D 00\r7EA 03 41 0D 00\r\r>")
        ])
    }

    @Test func extendedCANReportPreservesBothAddressesAndIncompleteCoverage() throws {
        let name = "can_full_report_29bit"
        try assertConversation(name, [
            ("ATDPN", "A7\r\r>"),
            ("0100", "18DAF110 06 41 00 88 18 00 01\r18DAF118 06 41 00 80 18 00 01\r\r>"),
            ("0140", "18DAF110 06 41 40 C0 00 00 00\r18DAF118 06 41 40 00 00 00 00\r\r>"),
            ("0101", "18DAF110 06 41 01 81 07 65 04\r18DAF118 06 41 01 00 04 00 00\r\r>"),
            ("0141", "18DAF110 06 41 41 00 07 65 00\r\r>"),
            ("010C", "18DAF110 04 41 0C 1A F8\r18DAF118 04 41 0C 00 00\r\r>"),
            ("03", "18DAF110 04 43 01 04 20\r18DAF118 02 43 00\r\r>"),
            ("07", "18DAF110 02 47 00\r\r>"),
            ("0A", "18DAF110 02 4A 00\r18DAF118 02 4A 00\r\r>"),
            ("020200", "18DAF110 05 42 02 00 04 20\r18DAF118 05 42 02 00 00 00\r\r>"),
            ("0902", "18DAF110 10 14 49 02 01 53 59 4E\r18DAF118 10 14 49 02 01 53 59 4E\r"
                + "18DAF110 21 54 48 45 54 31 43 30\r18DAF118 21 54 48 45 54 31 43 30\r"
                + "18DAF110 22 30 30 30 30 30 30 31\r18DAF118 22 30 30 30 30 30 30 31\r\r>"),
            ("0904", "18DAF110 10 13 49 04 01 46 41 4B\r18DAF118 10 13 49 04 01 46 41 4B\r"
                + "18DAF110 21 45 2D 43 41 4C 2D 41\r18DAF118 21 45 2D 43 41 4C 2D 43\r"
                + "18DAF110 22 00 00 00 00 00 00\r18DAF118 22 00 00 00 00 00 00\r\r>"),
            ("0906", "18DAF110 07 49 06 01 01 23 45 67\r18DAF118 07 49 06 01 00 00 00 2A\r\r>")
        ])

        let scenario = try Scenario.bundled(name)
        #expect(scenario.expectedScanSummary.pendingCodes == nil)
        var engine = ScenarioEngine(scenario: scenario)
        let plan = engine.plan(for: "0601")
        #expect(plan.matchedRequest == "0601")
        #expect(plan.postAction == .none)
        #expect(plan.pieces.map(\.delayMS) == [15, 0, 0, 0])
        #expect(plan.pieces.map { String(decoding: $0.bytes, as: UTF8.self) } == [
            "18DAF110 10 0A 46 01 10 8C FF E7\r",
            "18DAF118 10 0A 46 01 20 FE 12 34\r",
            "18DAF110 21 FF 9C 00 64 00 00 00\r",
            "18DAF118 21 00 00 FF FF 00 00 00\r\r>"
        ])
    }

    @Test func driveCycleReplyCanArriveWithoutMatchingSinceResetBaseline() throws {
        try assertConversation("can_readiness_missing_baseline", [
            ("0100", "7E8 06 41 00 80 00 00 01\r7EA 06 41 00 80 00 00 01\r\r>"),
            ("0101", "7E8 06 41 01 00 07 01 01\r\r>"),
            ("0120", "7E8 06 41 20 00 00 00 01\r7EA 06 41 20 00 00 00 01\r\r>"),
            ("0140", "7E8 06 41 40 80 00 00 00\r7EA 06 41 40 80 00 00 00\r\r>"),
            ("0141", "7E8 06 41 41 00 07 01 00\r7EA 06 41 41 00 07 01 00\r\r>")
        ])
    }

    @Test func mode06CanMixGradedOpaqueMissingAndNegativeReplies() throws {
        try assertConversation("can_mode06_mixed_coverage", [
            ("0100", "7E8 06 41 00 00 10 00 00\r7EA 06 41 00 00 10 00 00\r\r>"),
            ("010C", "7E8 04 41 0C 10 00\r7EA 04 41 0C 00 00\r\r>"),
            ("0600", "7E8 06 46 00 C0 00 00 00\r7EA 06 46 00 A0 00 00 00\r\r>"),
            ("0601", "7E8 10 0A 46 01 10 8C FF E7\r7EA 10 0A 46 01 20 FE 12 34\r"
                + "7E8 21 FF 9C 00 64 00 00 00\r7EA 21 00 00 FF FF 00 00 00\r\r>"),
            ("0602", "NO DATA\r\r>"),
            ("0603", "7EA 03 7F 06 12\r\r>")
        ])
    }

    @Test func transientGapDoesNotConsumeOtherSignalsOrCloseTheLink() throws {
        try assertConversation("can_live_sample_gap", [
            ("0100", "7E8 06 41 00 00 18 00 00\r\r>"),
            ("010C", "7E8 04 41 0C 00 00\r\r>"),
            ("010C", "NO DATA\r\r>"),
            ("010D", "7E8 03 41 0D 00\r\r>"),
            ("010C", "7E8 04 41 0C 0E 10\r\r>"),
            ("010C", "7E8 04 41 0C 0E 10\r\r>")
        ])
    }

    private func assertConversation(_ name: String, _ exchanges: [(String, String)]) throws {
        var engine = ScenarioEngine(scenario: try Scenario.bundled(name))
        for (request, expected) in exchanges {
            let plan = engine.plan(for: request)
            #expect(plan.joinedASCII == expected, "\(name) \(request)")
            #expect(plan.matchedRequest == request, "\(name) \(request)")
            #expect(plan.postAction == .none, "\(name) \(request)")
        }
    }
}

extension CANFixtureTests {
    @Test func adapterSetupDoesNotProveAVehicleConnection() throws {
        try assertConversation("can_vehicle_unavailable", [
            ("ATZ", "ATZ\rELM327 v1.5\r\r>"),
            ("ATE0", "ATE0\rOK\r\r>"),
            ("0100", "NO DATA\r\r>"),
            ("0100", "NO DATA\r\r>")
        ])
    }

    @Test func secondReadResolvesStoredCodesOnlyOnTheSameConnection() throws {
        let exchanges = [
            ("0100", "7E8 06 41 00 00 08 00 00\r\r>"),
            ("03", "NO DATA\r\r>"),
            ("07", "7E8 02 47 00\r\r>"),
            ("0A", "7E8 02 4A 00\r\r>"),
            ("010D", "7E8 03 41 0D 00\r\r>"),
            ("03", "7E8 04 43 01 03 01\r\r>"),
            ("03", "7E8 04 43 01 03 01\r\r>")
        ]
        try assertConversation("can_codes_recheck", exchanges)
        try assertConversation("can_codes_recheck", Array(exchanges.prefix(2)))
    }
}
