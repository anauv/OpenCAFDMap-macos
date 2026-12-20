import AppKit
import Foundation
import Observation

struct ESys: Codable, Identifiable, Hashable {
    let path: String, version: String, name: String
    let ok: Bool
    let released: String?
    let approx: Bool?
    let managed: Bool
    let how: String?
    let problem: String?
    let fit: String
    let fitText: String
    let short: String
    var id: String { path }
}

struct Psdz: Codable, Identifiable, Hashable {
    let path: String, version: String?, kind: String?, name: String
    let ok: Bool
    let until: String?
    let problem: String?
    let recommended: String
    let short: String
    var id: String { path }
}

struct Advice: Codable, Hashable {
    let text: String
    let level: String
    let better: String?
    let betterName: String?
}

struct Settings: Codable, Hashable {
    var launch_labels: Bool
    var launch_mac_dialogs: Bool
    var launch_mac_menubar: Bool
    var launch_backup: Bool
    var english: Bool
    var dataDir: String
}

struct Versions: Codable, Hashable { let defs: String, app: String }

struct LauncherState: Codable {
    let esys: [ESys]
    let psdz: [Psdz]
    let selEsys: String?
    let selPsdz: String?
    let advice: Advice
    let ready: Bool
    let combo: String
    var settings: Settings
    let versions: Versions
    let running: Bool
}

struct CheatValue: Codable, Hashable { let group: String, name: String, value: String, `where`: String }

struct Cheat: Codable, Identifiable, Hashable {
    let d: String, ecu: String, cafd: String, series: String, author: String
    let fn: [CheatValue]
    let text: String
    var id: String { text }
}

struct CheatList: Codable { let codes: [Cheat], ecus: [String] }

struct UpdateCheck: Codable { let current: String?, latest: String?, available: Bool }

@MainActor @Observable
final class Store {
    var state: LauncherState?
    var status = ""
    var busy = false
    var error: String?
    var cheats: CheatList?
    var importing = false
    var importLines: [String] = []
    var importDone: String?
    var defsUpdate: UpdateCheck?
    var appUpdate: UpdateCheck?

    func say(_ s: String) { status = s }

    /// Runs a command that returns the launcher state; shows errors in an alert.
    func act(_ args: [String]) async {
        do {
            state = try Backend.decode(LauncherState.self, try await Backend.run(args, progress: say))
        } catch {
            self.error = error.localizedDescription
        }
    }

    func load() async {
        Backend.syncProgramFiles()
        await act(["state"])
        if state != nil { status = "Ready." }
        _ = try? await Backend.run(["refresh-defs"], progress: say)   // names after a definition update
        status = "Ready."
    }

    func select(esys: String) async { if esys != state?.selEsys { await act(["select-esys", esys]) } }
    func select(psdz: String) async { if psdz != state?.selPsdz { await act(["select-psdz", psdz]) } }
    func setOption(_ key: String, _ value: Bool) async {
        let paths: [String: WritableKeyPath<Settings, Bool>] = [
            "launch_labels": \.launch_labels, "launch_mac_dialogs": \.launch_mac_dialogs,
            "launch_mac_menubar": \.launch_mac_menubar, "launch_backup": \.launch_backup, "english": \.english]
        if let kp = paths[key] { state?.settings[keyPath: kp] = value }   // the switch moves at once
        await act(["set", key, value ? "true" : "false"])
    }
    func removeEsys(_ e: ESys, trash: Bool = false) async { await act(["remove-esys", e.path] + (trash ? ["--trash"] : [])) }
    func removePsdz(_ p: Psdz) async { await act(["remove-psdz", p.path]) }
    func addPsdz(_ url: URL) async { await act(["add-psdz", url.path]) }
    func dataDir(_ url: URL) async { await act(["data-dir", url.path]) }

    func importSource(_ url: URL) async {
        importing = true
        importDone = nil
        importLines = ["Looking at \(url.lastPathComponent)…"]
        struct Imported: Decodable { let added: [String]; let state: LauncherState }
        do {
            let r = try Backend.decode(Imported.self, try await Backend.run(["import", url.path]) { line in
                self.importLines.append(line)
            })
            state = r.state
            importDone = "Added " + r.added.joined(separator: ", ") + "."
        } catch {
            importLines.append(error.localizedDescription)
            importDone = ""
        }
    }

    func launch() async {
        busy = true
        defer { busy = false }
        struct Launched: Decodable { let pid: Int; let text: String }
        do {
            let r = try Backend.decode(Launched.self, try await Backend.run(["launch"], progress: say))
            status = r.text
            await act(["state"])
        } catch {
            status = "E-Sys didn't start."
            self.error = error.localizedDescription
        }
    }

    func loadCheats() async {
        guard cheats == nil else { return }
        cheats = try? Backend.decode(CheatList.self, try await Backend.run(["cheats"]))
    }

    func checkUpdates() async {
        defsUpdate = try? Backend.decode(UpdateCheck.self, try await Backend.run(["check-defs"]))
        appUpdate = try? Backend.decode(UpdateCheck.self, try await Backend.run(["check-app"]))
    }

    func updateDefinitions() async {
        busy = true
        defer { busy = false }
        do {
            _ = try await Backend.run(["update-defs"], progress: say)
            cheats = nil
            await act(["state"])
            await checkUpdates()
            status = "Labels and cheat codes are up to date."
        } catch {
            self.error = error.localizedDescription
        }
    }

    func downloadApp() async {
        _ = try? await Backend.run(["app-download", appUpdate?.latest ?? ""], progress: say)
    }

    static func reveal(_ path: String) {
        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)])
    }
}
