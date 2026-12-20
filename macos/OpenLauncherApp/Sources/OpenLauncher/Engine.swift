import AppKit
import Foundation
import Observation

// MARK: - The engine: E-Sys running hidden, driven through esys/engine.js

/// One JSON value from the engine (results are free-form; screens decode what they need).
typealias JSON = [String: Any]

/// Talks to the engine bridge inside E-Sys (esys/engine.js): POST /v1/call {op, args}, GET /v1/state.
/// The port and token come from the engine file E-Sys writes when it starts (workspace/engine.json).
struct EngineClient: Sendable {
    let port: Int
    let token: String
    let pid: Int32

    struct Failure: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    static func fromFile(_ url: URL) -> EngineClient? {
        guard let d = try? Data(contentsOf: url),
              let o = try? JSONSerialization.jsonObject(with: d) as? JSON,
              let port = o["port"] as? Int, let token = o["token"] as? String else { return nil }
        let pid = Int32((o["pid"] as? Int) ?? 0)
        guard pid > 0, kill(pid, 0) == 0 else { return nil }      // left behind by an E-Sys that has quit
        return EngineClient(port: port, token: token, pid: pid)
    }

    private func request(_ path: String, body: Data? = nil, timeout: TimeInterval) async throws -> Any {
        var r = URLRequest(url: URL(string: "http://127.0.0.1:\(port)\(path)")!, timeoutInterval: timeout)
        r.setValue(token, forHTTPHeaderField: "X-OpenLauncher-Token")
        if let body { r.httpMethod = "POST"; r.httpBody = body }
        let (data, _) = try await URLSession.shared.data(for: r)
        guard let o = try JSONSerialization.jsonObject(with: data) as? JSON else { throw Failure(message: "E-Sys sent an empty answer") }
        if (o["ok"] as? Bool) != true { throw Failure(message: (o["error"] as? String) ?? "E-Sys refused") }
        return o["result"] ?? NSNull()
    }

    /// Runs an engine op; returns its result as JSON objects (Any).
    func call(_ op: String, _ args: JSON = [:], timeout: TimeInterval = 120) async throws -> Any {
        let body = try JSONSerialization.data(withJSONObject: ["op": op, "args": args])
        return try await request("/v1/call", body: body, timeout: timeout)
    }

    /// Runs an engine op and decodes its result.
    func call<T: Decodable>(_ op: String, _ args: JSON = [:], as: T.Type, timeout: TimeInterval = 120) async throws -> T {
        let any = try await call(op, args, timeout: timeout)
        let data = try JSONSerialization.data(withJSONObject: any, options: [.fragmentsAllowed])
        return try JSONDecoder().decode(T.self, from: data)
    }

    func state() async throws -> EngineState {
        let any = try await request("/v1/state", timeout: 10)
        return try JSONDecoder().decode(EngineState.self, from: JSONSerialization.data(withJSONObject: any))
    }
}

struct EngineConnection: Codable, Hashable {
    let project: String?, vehicleInfo: String?, url: String?, type: String?, series: String?, iStep: String?
}

/// A window E-Sys opened (question, message, progress); the app shows it and answers it.
struct EngineDialog: Codable, Hashable, Identifiable {
    struct Button: Codable, Hashable { let text: String; let enabled: Bool }
    struct Field: Codable, Hashable { let name: String?; let text: String?; let secret: Bool }
    struct Progress: Codable, Hashable { let value: Int; let max: Int; let indeterminate: Bool; let text: String? }
    let id: String, title: String, text: String
    let buttons: [Button]
    let fields: [Field]
    let progress: Progress?
    let modal: Bool
}

struct EngineState: Codable, Hashable {
    let ready: Bool
    let mode: String
    let module: String?
    let connected: Bool
    let connection: EngineConnection?
    let status: [String]
    let dialogs: [EngineDialog]
}

/// The E-Sys engine as the app sees it: start it hidden, follow its state, relay its dialogs.
@MainActor @Observable
final class Engine {
    enum Phase: Equatable { case off, starting(String), running, failed(String) }

    var phase: Phase = .off
    var state: EngineState?
    var client: EngineClient?
    /// Bumped when E-Sys's data changes in a way screens should reload (connected, read, coded…).
    var generation = 0
    var lastError: String?
    /// A screen asks the sidebar to show another screen (e.g. Coding opens an NCD in the Coding Editor).
    var requestedFeature: String?

    private var poller: Task<Void, Never>?

    var engineFile: URL { Backend.appDir.appending(path: "workspace/engine.json") }
    var connected: Bool { state?.connected ?? false }
    var classic: Bool { state?.mode == "classic" }

    /// Looks for an engine that is already running (the app was restarted while E-Sys kept running).
    func attachIfRunning() {
        guard client == nil, let c = EngineClient.fromFile(engineFile) else { return }
        client = c
        phase = .running
        startPolling()
    }

    /// Starts the selected E-Sys with its window hidden; the app's Vehicle screens drive it.
    func start(_ store: Store) async {
        attachIfRunning()
        if client != nil { return }
        phase = .starting("Starting E-Sys…")
        try? FileManager.default.removeItem(at: engineFile)
        do {
            _ = try await Backend.run(["launch", "--engine"]) { msg in self.phase = .starting(msg) }
        } catch {
            phase = .failed(error.localizedDescription)
            return
        }
        phase = .starting("Waiting for E-Sys…")
        for _ in 0..<180 {                          // E-Sys takes 10–60 s to start
            if let c = EngineClient.fromFile(engineFile), (try? await c.state())?.ready == true {
                client = c
                phase = .running
                startPolling()
                await store.act(["state"])
                return
            }
            try? await Task.sleep(for: .seconds(1))
        }
        phase = .failed("E-Sys didn't come up. Its log: Help > Show Activity Log, or workspace/logs/esys.log.")
    }

    private func startPolling() {
        poller?.cancel()
        poller = Task { [weak self] in
            var misses = 0
            while !Task.isCancelled {
                guard let self, let c = self.client else { return }
                do {
                    let s = try await c.state()
                    misses = 0
                    let dialogsClosed = !(self.state?.dialogs.isEmpty ?? true) && s.dialogs.isEmpty
                    if s.connected != self.state?.connected || dialogsClosed { self.generation += 1 }   // E-Sys finished something
                    if s != self.state { self.state = s }
                } catch {
                    misses += 1
                    if kill(c.pid, 0) != 0 || misses > 20 {      // E-Sys quit
                        self.client = nil
                        self.state = nil
                        self.phase = .off
                        return
                    }
                }
                try? await Task.sleep(for: .milliseconds(700))
            }
        }
    }

    /// Runs an op; errors go to `lastError` (shown by the screen) and return nil.
    @discardableResult
    func run(_ op: String, _ args: JSON = [:]) async -> Any? {
        guard let client else { return nil }   // not started yet: the screen shows the Start button
        do { return try await client.call(op, args) } catch { report(error); return nil }
    }

    func run<T: Decodable>(_ op: String, _ args: JSON = [:], as t: T.Type) async -> T? {
        guard let client else { return nil }   // not started yet: the screen shows the Start button
        do { return try await client.call(op, args, as: t) } catch { report(error); return nil }
    }

    /// A screen that went away cancels its calls: that's not an error to show.
    private func report(_ error: Error) {
        if error is CancellationError || (error as? URLError)?.code == .cancelled { return }
        lastError = error.localizedDescription
    }

    func answer(_ d: EngineDialog, _ button: String) async {
        await run("ui.answer", ["id": d.id, "button": button])
        generation += 1
    }

    /// Shows E-Sys's own window (for what the app has no screen for yet) or hides it again.
    func setClassic(_ on: Bool) async {
        await run("ui.window", ["mode": on ? "classic" : "engine"])
        if on { NSRunningApplication(processIdentifier: client?.pid ?? 0)?.activate() }
    }

    func quit() {
        guard let c = client else { return }
        kill(c.pid, SIGTERM)
    }
}
