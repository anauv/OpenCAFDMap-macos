import AppKit
import SwiftUI
import UniformTypeIdentifiers

// MARK: - Coding Editor: the NCD open in E-Sys's FDL editor (esys/engine/fdl.js), cheat codes on the right

struct FdlInfo: Codable, Hashable {
    let open: Bool
    let file: String?, ecu: String?, cafd: String?, version: String?
    let dirty: Bool?
}

struct FdlFunction: Codable, Hashable, Identifiable {
    let path: [Int]
    let group: String?
    let label: String
    let name: String?
    let current: String?
    let raw: String
    let values: Int
    var id: [Int] { path }
    var value: String { valueShort(current) }
}

struct FdlDetail: Codable, Hashable {
    struct Value: Codable, Hashable { let name: String?; let hex: String; let current: Bool }
    let name: String?, label: String?, comment: String?, current: String?
    let raw: String
    let values: [Value]
    let editable: Bool
}

struct FdlCheatStep: Codable, Hashable {
    let fname: String?, status: String, current: String, target: String, comment: String
}

struct FdlCheat: Codable, Hashable, Identifiable {
    let index: Int, desc: String, author: String, sheet: String, status: String
    let steps: [FdlCheatStep]
    var id: Int { index }
}

struct FdlCheats: Codable {
    let cafd: String, version: String, ecu: String
    let applyEnabled: Bool
    let applyOffReason: String?
    let codes: [FdlCheat]
}

struct FDLScreen: View {
    @Environment(Engine.self) private var engine
    @State private var info: FdlInfo?
    @State private var functions: [FdlFunction] = []
    @State private var selection: FdlFunction.ID?
    @State private var detail: FdlDetail?
    @State private var search = ""
    @State private var onlyActive = false
    @State private var rawText = ""
    @State private var cheats: FdlCheats?
    @State private var showCheats = true

    var body: some View {
        EngineScreen(title: "Coding Editor", subtitle: subtitle) {
            if info?.open == true {
                HStack(spacing: 0) {
                    VStack(spacing: 0) {
                        functionTable.frame(minHeight: 160, maxHeight: .infinity)
                        Divider()
                        detailPane.frame(height: 220)
                    }
                    .frame(minWidth: 460, maxWidth: .infinity, maxHeight: .infinity)
                    if showCheats {
                        Divider()
                        CheatPane(cheats: cheats) { c in Task { await apply(c) } }
                            .frame(width: 360)
                            .frame(maxHeight: .infinity)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                emptyState
            }
        }
        .toolbar {
            ToolbarItemGroup {
                Button { openFile() } label: { Label("Open NCD…", systemImage: "folder") }
                Button { Task { await save() } } label: { Label("Save", systemImage: "square.and.arrow.down") }
                    .disabled(!(info?.dirty ?? false))
                    .keyboardShortcut("s")
                Toggle(isOn: $showCheats) { Label("Cheat Codes", systemImage: "sidebar.right") }
            }
        }
        .task(id: engine.generation) { await reload() }
        .onChange(of: selection) { _, _ in Task { await loadDetail() } }
    }

    var subtitle: String {
        guard let i = info, i.open else { return "Edit coding data (NCD) with readable names. Values change in E-Sys's editor; you save and code them." }
        let file = (i.file as NSString?)?.lastPathComponent ?? ""
        return "\(i.ecu ?? "") · CAFD \(i.cafd ?? "") · \(i.version ?? "") — \(file)\((i.dirty ?? false) ? " (edited)" : "")"
    }

    var emptyState: some View {
        VStack(spacing: 12) {
            Spacer()
            Image(systemName: "slider.horizontal.3").font(.system(size: 40, weight: .light)).foregroundStyle(.secondary)
            Text("No coding data open").font(.title3.weight(.semibold))
            Text("Read coding data on the Coding screen, or open an NCD file.").foregroundStyle(.secondary)
            Button("Open NCD…") { openFile() }.controlSize(.large)
            Spacer()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    var shown: [FdlFunction] {
        functions.filter { f in
            (!onlyActive || f.value.lowercased() == "aktiv") &&
            (search.isEmpty || f.label.localizedCaseInsensitiveContains(search) || f.value.localizedCaseInsensitiveContains(search)
             || (f.group ?? "").localizedCaseInsensitiveContains(search))
        }
    }

    var functionTable: some View {
        VStack(spacing: 0) {
            HStack {
                TextField("Search functions, values or groups", text: $search).textFieldStyle(.roundedBorder)
                Toggle("Only aktiv", isOn: $onlyActive).toggleStyle(.checkbox)
                Text("\(shown.count) of \(functions.count)").font(.caption).foregroundStyle(.secondary).monospacedDigit()
            }
            .padding(10)
            Table(shown, selection: $selection) {
                TableColumn("Function") { f in Text(f.label).lineLimit(1).help(f.label) }
                    .width(min: 160, ideal: 280)
                TableColumn("Value") { f in ValuePill(value: f.value) }
                    .width(min: 90, ideal: 130)
                TableColumn("Raw") { f in Text(f.raw).font(.caption.monospaced()).foregroundStyle(.secondary) }
                    .width(min: 40, ideal: 60)
                TableColumn("Group") { f in Text(f.group ?? "").foregroundStyle(.secondary).lineLimit(1) }
                    .width(min: 80, ideal: 160)
            }
            .frame(minHeight: 120, maxHeight: .infinity)
        }
    }

    @ViewBuilder var detailPane: some View {
        if let d = detail, selection != nil {
            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    Text(d.label ?? d.name ?? "").font(.headline).textSelection(.enabled)
                    if let c = d.comment, !c.isEmpty {
                        Text(c).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                    }
                    if !d.values.isEmpty {
                        VStack(alignment: .leading, spacing: 4) {
                            ForEach(d.values, id: \.self) { v in
                                Button {
                                    Task { await set(["value": v.name ?? ""]) }
                                } label: {
                                    HStack {
                                        Image(systemName: v.current ? "largecircle.fill.circle" : "circle")
                                            .foregroundStyle(v.current ? Color.accentColor : .secondary)
                                        ValuePill(value: valueShort(v.name))
                                        Text(v.hex).font(.caption.monospaced()).foregroundStyle(.secondary)
                                        Text(conditions(v.name)).font(.caption).foregroundStyle(.tertiary).lineLimit(1)
                                        Spacer()
                                    }
                                    .contentShape(Rectangle())
                                }
                                .buttonStyle(.plain)
                                .disabled(!d.editable || v.current)
                            }
                        }
                    }
                    HStack {
                        Text("Raw value").foregroundStyle(.secondary)
                        TextField("hex bytes", text: $rawText).font(.body.monospaced()).frame(maxWidth: 220)
                            .onSubmit { Task { await set(["hex": rawText]) } }
                        Button("Set") { Task { await set(["hex": rawText]) } }
                            .disabled(rawText.replacingOccurrences(of: " ", with: "").uppercased() == d.raw || !d.editable)
                    }
                }
                .padding(14)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        } else {
            Text("Pick a function to see and change its value.").foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    /// "wert_01 aktiv [(#3493 | #75) & !#383]" -> "(#3493 | #75) & !#383"
    func conditions(_ s: String?) -> String {
        guard let s, let r = s.range(of: #"\[([^\]]*)\]$"#, options: .regularExpression) else { return "" }
        return String(s[r]).trimmingCharacters(in: CharacterSet(charactersIn: "[]"))
    }

    // MARK: actions

    func reload() async {
        guard engine.phase == .running else { return }
        info = await engine.run("fdl.info", as: FdlInfo.self)
        guard info?.open == true else { functions = []; cheats = nil; return }
        functions = await engine.run("fdl.functions", as: [FdlFunction].self) ?? []
        cheats = await engine.run("fdl.cheats", as: FdlCheats.self)
        await loadDetail()
    }

    func loadDetail() async {
        guard let p = selection else { detail = nil; return }
        detail = await engine.run("fdl.function", ["path": p], as: FdlDetail.self)
        rawText = detail.map { spaced($0.raw) } ?? ""
    }

    func spaced(_ hex: String) -> String {
        stride(from: 0, to: hex.count, by: 2).map { i -> String in
            let a = hex.index(hex.startIndex, offsetBy: i)
            return String(hex[a..<hex.index(a, offsetBy: min(2, hex.count - i))])
        }.joined(separator: " ")
    }

    func set(_ args: JSON) async {
        guard let p = selection else { return }
        var a = args
        a["path"] = p
        guard await engine.run("fdl.set", a) != nil else { return }
        await refreshAfterEdit()
    }

    func refreshAfterEdit() async {
        info = await engine.run("fdl.info", as: FdlInfo.self)
        functions = await engine.run("fdl.functions", as: [FdlFunction].self) ?? functions
        cheats = await engine.run("fdl.cheats", as: FdlCheats.self)
        await loadDetail()
    }

    func apply(_ c: FdlCheat) async {
        struct Applied: Decodable { let done: Int; let skipped: [String]; let errors: [String] }
        guard let r = await engine.run("fdl.applyCheat", ["index": c.index, "desc": c.desc], as: Applied.self) else { return }
        if !r.errors.isEmpty { engine.lastError = r.errors.joined(separator: "\n") }
        await refreshAfterEdit()
    }

    func save() async {
        guard await engine.run("fdl.save") != nil else { return }
        info = await engine.run("fdl.info", as: FdlInfo.self)
    }

    func openFile() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [UTType(filenameExtension: "ncd") ?? .data, .data]
        panel.allowsOtherFileTypes = true
        panel.message = "Choose an NCD (coding data) or a CAF file"
        guard panel.runModal() == .OK, let url = panel.url else { return }
        Task {
            guard await engine.run("fdl.open", ["file": url.path]) != nil else { return }
            try? await Task.sleep(for: .seconds(1))
            selection = nil
            await reload()
        }
    }
}

/// Cheat codes for the open NCD, checked against its CAFD version (esys/cheatsheet.js does the checking).
struct CheatPane: View {
    let cheats: FdlCheats?
    let apply: (FdlCheat) -> Void
    @State private var search = ""
    @State private var showAll = false
    @State private var picked: FdlCheat.ID?

    static let statusText: [String: (String, Color)] = [
        "ok": ("compatible", .green), "set": ("already set", .blue), "partial": ("partly compatible", .orange),
        "custom": ("custom value", .orange), "bad": ("not for this version", .red),
    ]
    static let stepText: [String: String] = [
        "ok": "will be set", "set": "already set", "custom": "custom value", "nofunc": "not in this version", "noval": "value not in this version",
    ]

    var shown: [FdlCheat] {
        (cheats?.codes ?? []).filter { c in
            (showAll || c.status != "bad") &&
            (search.isEmpty || c.desc.localizedCaseInsensitiveContains(search) || c.sheet.localizedCaseInsensitiveContains(search))
        }
        .sorted { (order($0.status), $0.desc) < (order($1.status), $1.desc) }
    }
    func order(_ s: String) -> Int { ["ok": 0, "custom": 1, "partial": 2, "set": 3, "bad": 4][s] ?? 5 }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: 6) {
                Text("Cheat Codes").font(.headline)
                if let c = cheats {
                    Text("\(c.codes.filter { $0.status != "bad" }.count) of \(c.codes.count) fit this version").font(.caption).foregroundStyle(.secondary)
                }
                HStack {
                    TextField("Search", text: $search).textFieldStyle(.roundedBorder)
                    Toggle("All", isOn: $showAll).toggleStyle(.checkbox).help("Also show codes that don't fit this version")
                }
            }
            .padding(10)
            List(shown, selection: $picked) { c in
                VStack(alignment: .leading, spacing: 3) {
                    Text(c.desc).font(.callout).lineLimit(2)
                    HStack(spacing: 6) {
                        let st = Self.statusText[c.status] ?? (c.status, .secondary)
                        Text(st.0).font(.caption2.weight(.medium)).foregroundStyle(st.1)
                        Text(c.sheet).font(.caption2).foregroundStyle(.tertiary).lineLimit(1)
                    }
                }
                .padding(.vertical, 2)
            }
            .listStyle(.inset)
            .frame(minHeight: 120, maxHeight: .infinity)
            if let c = shown.first(where: { $0.id == picked }) {
                Divider()
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(Array(c.steps.enumerated()), id: \.offset) { _, s in
                        VStack(alignment: .leading, spacing: 1) {
                            HStack {
                                Text(s.fname ?? "?").font(.caption.weight(.medium)).lineLimit(1)
                                Spacer()
                                Text(Self.stepText[s.status] ?? s.status).font(.caption2).foregroundStyle(.secondary)
                            }
                            Text("\(valueShort(s.current)) → \(valueShort(s.target))").font(.caption2).foregroundStyle(.secondary).lineLimit(1)
                        }
                    }
                    if !c.author.isEmpty { Text("Author: \(c.author)").font(.caption2).foregroundStyle(.tertiary) }
                    HStack {
                        if let why = cheats?.applyOffReason { Text(why).font(.caption2).foregroundStyle(.orange).lineLimit(3) }
                        Spacer()
                        Button("Apply") { apply(c) }
                            .buttonStyle(.borderedProminent)
                            .disabled(!(cheats?.applyEnabled ?? false) || c.status == "bad" || c.status == "set")
                            .help("Sets these values in the open NCD. Nothing goes to the car until you save and code.")
                    }
                }
                .padding(10)
                .frame(height: 250)
            }
        }
        .background(.background)
    }
}
