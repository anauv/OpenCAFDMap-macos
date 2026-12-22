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
    let managed: Bool?
    let drive: String?
    var id: String { path }
}

/// Where imported psdzdata can go: this Mac or a connected drive (SD card, external disk).
struct Drive: Codable, Identifiable, Hashable {
    let name: String, path: String, store: String
    let free: Double, total: Double
    let home: Bool
    var id: String { store }
    var freeText: String { ByteCountFormatter.string(fromByteCount: Int64(free), countStyle: .file) + " free" }
}

/// A psdzdata source waiting for the drive to copy it to.
struct PsdzSource: Identifiable { let url: URL; let drives: [Drive]; var id: URL { url } }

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
    var launch_mac_theme: Bool?
    var launch_backup: Bool
    var english: Bool
    var dataDir: String
}

/// Names made ahead of time for every CAFD in one psdzdata (ocm/label_cache.py).
struct Labels: Codable, Hashable {
    let id: String
    var on: Bool
    let total: Int, ready: Int, failed: Int, cloud: Int, bytes: Int
    let problem: String
}

struct LabelState: Codable {
    var psdz: [String: Labels]          // by the psdzdata's path in the list
    let running: Bool
    let progress: String
}

/// progress.json, which label_cache.py keeps up to date while it works: the psdzdata it's at, and the numbers of each.
struct LabelProgress: Codable, Hashable {
    struct Count: Codable, Hashable { let done: Int, total: Int, failed: Int }
    let state: String
    let id: String?, fraction: Double?, left: Double?, time: Double
    let psdz: [String: Count]?
    var working: Bool {
        (state == "running" || state == "starting") && Date().timeIntervalSince1970 - time < (state == "running" ? 30 : 180)
    }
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

/// One value a cheat code sets, as stored in the FDL sheet (and edited in the code editor).
struct CheatRaw: Codable, Hashable, Identifiable {
    var group = "", start = "", end = "", mask = "", comment = "", value = ""
    var uid = UUID()
    var id: UUID { uid }
    enum CodingKeys: String, CodingKey { case group, start, end, mask, comment, value }
}

struct Cheat: Codable, Identifiable, Hashable {
    let id: String
    let d: String, ecu: String, cafd: String, series: String, author: String
    let fn: [CheatValue]
    let raw: [CheatRaw]
    let sheet: String
    let mine: Bool
    let text: String
    /// Sorting by series puts codes without a series last.
    var seriesKey: String { series.isEmpty ? "\u{FFFF}" : series }
}

/// What the code editor sends to the backend.
struct CheatDraft: Codable {
    var d = "", ecu = "", cafd = "", series = ""
    var raw: [CheatRaw] = [CheatRaw()]
    init() {}
    init(_ c: Cheat, copy: Bool = false) {
        d = copy ? c.d + " (copy)" : c.d
        ecu = c.ecu; cafd = c.cafd; series = c.series
        raw = c.raw.isEmpty ? [CheatRaw()] : c.raw
    }
}

struct CheatList: Codable {
    let codes: [Cheat], ecus: [String]
    let hidden: Int
    let folder: String
    let picked: String?
}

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
    var importTitle = "Import E-Sys"
    var importDone: String?
    var pickDrive: PsdzSource?
    var defsUpdate: UpdateCheck?
    var appUpdate: UpdateCheck?

    var labels: LabelState?
    var labelProgress: LabelProgress?
    private var watching = false

    /// The line under the window title: what OpenLauncher is doing, and how far the names are.
    var subtitle: String {
        guard let p = labelProgress else { return status }
        return status + "  ·  Names " + (p.fraction ?? 0).formatted(.percent.precision(.fractionLength(0)))
    }

    func say(_ s: String) { status = s }

    /// Counts the names that are ready per psdzdata. "--start" makes what's missing for each one that is on, in the
    /// background: it goes on without this window.
    func updateLabels(_ args: String...) async {
        do {
            labels = try Backend.decode(LabelState.self, try await Backend.run(["labels"] + args))
        } catch {
            if args.count > 1 { self.error = error.localizedDescription }        // asked for by hand
            if args.count > 1 { labels = try? Backend.decode(LabelState.self, try await Backend.run(["labels"])) }
        }
        guard let l = labels, l.running, !watching else { return }
        watching = true
        var at: String?
        repeat {
            labelProgress = (try? Data(contentsOf: URL(fileURLWithPath: l.progress)))
                .flatMap { try? JSONDecoder().decode(LabelProgress.self, from: $0) }
            if let id = labelProgress?.id, id != at {        // on to the next psdzdata: count the last one again
                if at != nil { labels = try? Backend.decode(LabelState.self, try await Backend.run(["labels"])) }
                at = id
            }
            try? await Task.sleep(for: .seconds(1))
        } while labelProgress?.working == true
        labelProgress = nil
        watching = false
        await updateLabels()        // the final count, or further with what was changed in the meantime
    }

    func setLabels(_ p: Psdz, on: Bool) async {
        labels?.psdz[p.path]?.on = on                                            // the switch moves at once
        await updateLabels(on ? "--on" : "--off", p.path)
    }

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
        Task { await updateLabels("--start") }
    }

    func select(esys: String) async { if esys != state?.selEsys { await act(["select-esys", esys]) } }
    func select(psdz: String) async {
        guard psdz != state?.selPsdz else { return }
        await act(["select-psdz", psdz])
        Task { await updateLabels("--start") }
    }
    func setOption(_ key: String, _ value: Bool) async {
        let paths: [String: WritableKeyPath<Settings, Bool>] = [
            "launch_labels": \.launch_labels, "launch_mac_dialogs": \.launch_mac_dialogs,
            "launch_mac_menubar": \.launch_mac_menubar, "launch_backup": \.launch_backup, "english": \.english]
        if let kp = paths[key] { state?.settings[keyPath: kp] = value }   // the switch moves at once
        if key == "launch_mac_theme" { state?.settings.launch_mac_theme = value }
        await act(["set", key, value ? "true" : "false"])
    }
    func removeEsys(_ e: ESys, trash: Bool = false) async { await act(["remove-esys", e.path] + (trash ? ["--trash"] : [])) }
    func removePsdz(_ p: Psdz, trash: Bool = false) async { await act(["remove-psdz", p.path] + (trash ? ["--trash"] : [])) }
    /// Asks which drive to copy to when more than one is connected (and the psdzdata isn't in OpenLauncher's folder yet).
    func addPsdz(_ url: URL) async {
        let drives = (try? Backend.decode([Drive].self, try await Backend.run(["drives"]))) ?? []
        let inStore = url.path.contains("/OpenLauncher/psdzdata/")
        if drives.count > 1 && !inStore {
            pickDrive = PsdzSource(url: url, drives: drives)
        } else {
            await importSource(url, psdz: true)
        }
    }
    func addPsdz(_ url: URL, to drive: Drive) async { await importSource(url, psdz: true, to: drive.store) }
    func dataDir(_ url: URL) async { await act(["data-dir", url.path]) }

    func importSource(_ url: URL, psdz: Bool = false, to store: String? = nil) async {
        importTitle = psdz ? "Add psdzdata" : "Import E-Sys"
        importing = true
        importDone = nil
        importLines = ["Looking at \(url.lastPathComponent)…"]
        struct Imported: Decodable { let added: [String]; let state: LauncherState }
        do {
            let r = try Backend.decode(Imported.self, try await Backend.run((psdz ? ["add-psdz", url.path] : ["import", url.path]) + (store.map { ["--to", $0] } ?? [])) { line in
                self.importLines.append(line)
            })
            state = r.state
            importDone = "Added " + r.added.joined(separator: ", ") + "."
            Task { await updateLabels("--start") }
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

    /// Runs a cheat command; returns the id of the code to select, if any. Throws so the editor can show the error.
    @discardableResult
    func cheatCommand(_ args: [String]) async throws -> String? {
        let list = try Backend.decode(CheatList.self, try await Backend.run(args, progress: say))
        cheats = list
        Task { await updateLabels("--start") }      // a cheat code's name shows in the labels too
        return list.picked
    }

    func saveCheat(_ draft: CheatDraft, replaces: String?) async throws -> String? {
        let json = String(decoding: try JSONEncoder().encode(draft), as: UTF8.self)
        return try await cheatCommand(["cheat-save", json, replaces ?? ""])
    }

    func cheatAction(_ args: [String]) async {
        do { try await cheatCommand(args) } catch { self.error = error.localizedDescription }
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
            Task { await updateLabels("--start") }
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
