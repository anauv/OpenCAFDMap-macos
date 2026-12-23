import Foundation

/// Runs ocm/backend.py with the app's bundled Python, one command per call. Every stdout line is JSON:
/// {"msg": ...} while it works, then {"result": ...} or {"error": ...}.
enum Backend {
    static let support = FileManager.default.homeDirectoryForCurrentUser
        .appending(path: "Library/Application Support/OpenLauncher")
    static let resources = Bundle.main.resourceURL!

    /// The program files: copied from the app to a writable folder (definition updates, workspace, config.json).
    /// OCM_APP_DIR points at a source checkout instead, for development.
    static var appDir: URL {
        if let d = ProcessInfo.processInfo.environment["OCM_APP_DIR"] { return URL(fileURLWithPath: d) }
        return support.appending(path: "app")
    }
    static var python: String {
        let bundled = resources.appending(path: "python/bin/python3").path
        if FileManager.default.isExecutableFile(atPath: bundled) { return bundled }
        return ProcessInfo.processInfo.environment["OCM_PYTHON"] ?? "/usr/bin/python3"
    }
    static var log: URL { support.appending(path: "openlauncher.log") }

    /// First start, or a newer app: copy the program files, keeping workspace/, config.json and definitions from a
    /// newer definition update.
    static func syncProgramFiles() {
        let src = resources.appending(path: "app")
        guard ProcessInfo.processInfo.environment["OCM_APP_DIR"] == nil,
              FileManager.default.fileExists(atPath: src.path) else { return }
        try? FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)
        let script = #"""
        S="$1"; D="$2"
        if [ ! -f "$D/ocm/backend.py" ] || ! cmp -s "$S/.app_build" "$D/.app_build"; then
          KEEP=()
          if [ -f "$D/definitions.json" ] && [ "$D/definitions.json" -nt "$S/definitions.json" ]; then
            KEEP=(--exclude names --exclude definitions --exclude data --exclude definitions.json)
          fi
          # esys/ holds less than it did (ocm/patches.py); an E-Sys that was started from it still needs it
          pgrep -f "$D/esys/bootstrap.js" >/dev/null || rm -rf "$D/esys"
          rsync -a --exclude workspace --exclude config.json "${KEEP[@]}" "$S/" "$D/"
        fi
        """#
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/bash")
        p.arguments = ["-c", script, "sync", src.path, appDir.path]
        try? p.run()
        p.waitUntilExit()
    }

    static var environment: [String: String] {
        var env = ProcessInfo.processInfo.environment
        for (name, dir) in [("OCM_JAVA_HOME", "jre"), ("OCM_JAVA17_HOME", "jre17")] {     // for E-Sys up to 25.x, and 26
            let jre = resources.appending(path: dir).path
            if FileManager.default.fileExists(atPath: jre) { env[name] = jre }
        }
        let sz = resources.appending(path: "tools/7zip/7zz").path
        if FileManager.default.isExecutableFile(atPath: sz) { env["OCM_7ZZ"] = sz }
        let inno = resources.appending(path: "tools/innoextract/innoextract").path
        if FileManager.default.isExecutableFile(atPath: inno) { env["OCM_INNOEXTRACT"] = inno }
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        return env
    }

    struct Failure: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    /// Runs one command; `progress` gets each {"msg"} line. Returns the JSON of "result".
    static func run(_ args: [String], progress: (@MainActor (String) -> Void)? = nil) async throws -> Data {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: python)
        p.arguments = [appDir.appending(path: "ocm/backend.py").path] + args
        p.currentDirectoryURL = appDir
        p.environment = environment
        let out = Pipe()
        p.standardOutput = out
        p.standardInput = FileHandle.nullDevice
        if let h = try? logHandle() { p.standardError = h }
        try p.run()

        var result: Data?
        var failure: String?
        for try await line in out.fileHandleForReading.bytes.lines {
            guard let data = line.data(using: .utf8),
                  let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { continue }
            if let msg = obj["msg"] as? String {
                note(msg)
                if let progress { await progress(msg) }
            } else if let err = obj["error"] as? String {
                failure = err.isEmpty ? "Stopped." : err
            } else if obj.keys.contains("result") {
                result = try JSONSerialization.data(withJSONObject: ["result": obj["result"] ?? NSNull()],
                                                    options: [.fragmentsAllowed])
            }
        }
        p.waitUntilExit()
        if let failure { note("Error: " + failure); throw Failure(message: failure) }
        guard let result else { throw Failure(message: "OpenLauncher's helper stopped unexpectedly (see \(log.path)).") }
        return result
    }

    static func decode<T: Decodable>(_ type: T.Type, _ data: Data) throws -> T {
        try JSONDecoder().decode(ResultWrap<T>.self, from: data).result
    }

    static func logHandle() throws -> FileHandle {
        try? FileManager.default.createDirectory(at: support, withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: log.path) { FileManager.default.createFile(atPath: log.path, contents: nil) }
        let h = try FileHandle(forWritingTo: log)
        h.seekToEndOfFile()
        return h
    }

    static func note(_ line: String) {
        let stamp = ISO8601DateFormatter().string(from: Date())
        if let h = try? logHandle(), let d = "\(stamp) \(line)\n".data(using: .utf8) {
            h.write(d)
            try? h.close()
        }
    }
}

struct ResultWrap<T: Decodable>: Decodable { let result: T }
