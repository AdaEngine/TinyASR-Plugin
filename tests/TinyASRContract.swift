import AdaScriptCompilerCore
import AdaScripting
import Foundation
import Testing

@Suite("TinyASR desktop script")
@MainActor
struct TinyASRContract {
    typealias Value = AdaScriptSystemValue

    @Test func drivesWorkerAndReducesFragmentedReplies() throws {
        let path = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("TinyASR.ada")
        let source = AdaScriptSource(path: "TinyASR.ada", source: try String(contentsOf: path, encoding: .utf8))
        let analysis = AdaScriptAnalyzer.analyze(sources: [source])
        #expect(analysis.typeIssues.isEmpty)
        let schema = try #require(AdaScriptSchemaParser.parseTools(sources: [source]).first)
        let runtime = try AdaScriptToolRuntime(sources: [source], schema: schema, grantedPermissions: schema.permissions)
        defer { runtime.deactivate() }
        try runtime.activate(requirePanel: false)
        #expect(runtime.takeSystemRequests().map(\.operation) == ["speech.register"])
        try runtime.deliverSpeechEvent(.object(["status": .string("start"), "language": .string("ru")]))
        let spawn = try #require(runtime.takeSystemRequests().first)
        #expect(spawn.operation == "process.spawn")
        #expect(spawn.arguments == [.string("recognizer"), .array([.string("ru")])])
        let worker = try #require(spawn.ticket)
        try runtime.deliverSystemEvent(.init(ticket: worker, status: .ready))
        #expect(runtime.takeSystemRequests().isEmpty)
        func reply(_ text: String) throws -> [AdaScriptSystemRequest] {
            let frame = Data([UInt8(text.utf8.count), 0, 0, 0]) + Data(text.utf8)
            for part in [frame.prefix(2), frame.dropFirst(2)] {
                try runtime.deliverSystemEvent(.init(ticket: worker, status: .data, payload: .object([
                    "channel": .string("stdout"), "data": .bytes(part)
                ])))
            }
            return runtime.takeSystemRequests()
        }
        #expect(try reply(#"{"ready":1}"#).map(\.operation) == ["speech.ready"])
        let audio: Value = .object(["status": .string("audio"), "data": .bytes(Data([0, 0, 0, 0]))])
        try runtime.deliverSpeechEvent(audio)
        let write = try #require(runtime.takeSystemRequests().first)
        #expect(write.arguments.last == .bytes(Data([4, 0, 0, 0, 0, 0, 0, 0])))
        let first = try reply(#"[{"type":"commit","words":[{"text":"Добрый"}]},{"type":"partial","open":[],"tail":[{"text":"день"}]}]"#)
        #expect(first.map(\.operation) == ["speech.preview", "speech.ready"])
        #expect(first.first?.arguments == [.string("Добрый день")])
        try runtime.deliverSpeechEvent(audio)
        _ = runtime.takeSystemRequests()
        #expect(try reply(#"[{"type":"eou"}]"#).map(\.operation) == ["speech.ready"])
        try runtime.deliverSpeechEvent(.object(["status": .string("finish")]))
        #expect(runtime.takeSystemRequests().first?.arguments.last == .bytes(Data([0, 0, 0, 0])))
        #expect(try reply(#"[{"type":"replace","words":[{"text":"Привет"},{"text":"!","join":true}]}]"#).isEmpty)
        try runtime.deliverSystemEvent(.init(ticket: worker, status: .completed, payload: .object(["exitCode": .integer(0)])))
        let final = try #require(runtime.takeSystemRequests().first)
        #expect(final.operation == "speech.finish")
        #expect(final.arguments == [.string("Привет!")])
    }
}
