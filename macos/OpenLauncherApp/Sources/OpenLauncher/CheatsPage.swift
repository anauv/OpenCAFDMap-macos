import AppKit
import SwiftUI
import UniformTypeIdentifiers

/// What the code editor sheet is open for.
struct EditRequest: Identifiable {
    let id = UUID()
    var draft: CheatDraft
    var replaces: String?        // the code being changed; nil = a new code
    var original: Cheat?
}

struct CheatsPage: View {
    @Environment(Store.self) private var store
    @State private var search = ""
    @State private var ecu = ""
    @State private var picked: String?
    @State private var editing: EditRequest?
    @State private var removing: Cheat?
    @State private var dropping = false
    @State private var sortOrder: [KeyPathComparator<Cheat>] = []

    var filtered: [Cheat] {
        let all = store.cheats?.codes ?? []
        let words = search.lowercased().split(separator: " ")
        let hits = all.filter { c in
            (ecu.isEmpty || c.ecu == ecu) && words.allSatisfy { c.text.lowercased().contains($0) }
        }
        return sortOrder.isEmpty ? hits : hits.sorted(using: sortOrder)
    }

    var body: some View {
        let rows = filtered
        HSplitView {
            VStack(spacing: 0) {
                filterBar
                Divider()
                table(rows)
            }
            .frame(minWidth: 460, idealWidth: 620)
            detail(rows.first { $0.id == picked })
                .frame(minWidth: 280, idealWidth: 330, maxWidth: 460, maxHeight: .infinity)
        }
        .navigationTitle("Cheat codes")
        .navigationSubtitle(store.cheats.map { "\(rows.count) of \($0.codes.count) codes" } ?? "")
        .task { await store.loadCheats() }
        .sheet(item: $editing) { req in
            CheatEditor(request: req) { id in picked = id }
        }
        .confirmationDialog(removeTitle, isPresented: Binding(get: { removing != nil }, set: { if !$0 { removing = nil } }),
                            presenting: removing) { c in
            Button("Remove", role: .destructive) {
                Task { await store.cheatAction(["cheat-delete", c.id]); picked = nil }
            }
        } message: { c in
            Text(c.mine ? "It's deleted from My codes."
                        : "It's hidden from the list. Restore Removed Codes brings it back.")
        }
        .dropDestination(for: URL.self) { urls, _ in
            let xmls = urls.filter { $0.pathExtension.lowercased() == "xml" }
            guard !xmls.isEmpty else { return false }
            Task { for u in xmls { await store.cheatAction(["cheat-import", u.path]) } }
            return true
        } isTargeted: { dropping = $0 }
        .overlay {
            if dropping {
                RoundedRectangle(cornerRadius: 12).strokeBorder(Color.accentColor, style: StrokeStyle(lineWidth: 3, dash: [8]))
                    .padding(8).allowsHitTesting(false)
            }
        }
    }

    var removeTitle: String { "Remove “\(removing?.d ?? "")”?" }

    var filterBar: some View {
        HStack(spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: "magnifyingglass").foregroundStyle(.secondary)
                TextField("Search codes, ECUs, parameters", text: $search)
                    .textFieldStyle(.plain)
                if !search.isEmpty {
                    Button { search = "" } label: { Image(systemName: "xmark.circle.fill") }
                        .buttonStyle(.plain).foregroundStyle(.secondary)
                }
            }
            .padding(.horizontal, 8)
            .frame(height: 26)
            .background(.quaternary.opacity(0.6), in: RoundedRectangle(cornerRadius: 7))
            Picker("ECU", selection: $ecu) {
                Text("All ECUs").tag("")
                Divider()
                ForEach(store.cheats?.ecus ?? [], id: \.self) { Text($0).tag($0) }
            }
            .pickerStyle(.menu)
            .labelsHidden()
            .fixedSize()
            .help("Show the codes of one ECU")
            Button { editing = EditRequest(draft: newDraft()) } label: { Image(systemName: "plus") }
                .help("New cheat code")
            Menu {
                Button("New Code…") { editing = EditRequest(draft: newDraft()) }
                Button("Import Cheat Sheet…") { chooseImport() }
                Divider()
                Button("Show Cheat Sheet Folder") {
                    if let f = store.cheats?.folder, !f.isEmpty { NSWorkspace.shared.open(URL(fileURLWithPath: f)) }
                }
                .disabled((store.cheats?.folder ?? "").isEmpty)
                Button("Restore Removed Codes (\(store.cheats?.hidden ?? 0))") {
                    Task { await store.cheatAction(["cheat-restore"]) }
                }
                .disabled((store.cheats?.hidden ?? 0) == 0)
            } label: { Image(systemName: "ellipsis.circle") }
                .menuStyle(.borderlessButton)
                .menuIndicator(.hidden)
                .fixedSize()
                .help("Import, folder, restore")
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
    }

    /// A new code starts with the ECU filter's ECU.
    func newDraft() -> CheatDraft {
        var d = CheatDraft()
        if !ecu.isEmpty {
            d.ecu = ecu
            d.cafd = store.cheats?.codes.first { $0.ecu == ecu && !$0.cafd.isEmpty }?.cafd ?? ""
        }
        return d
    }

    func table(_ rows: [Cheat]) -> some View {
        Table(rows, selection: $picked, sortOrder: $sortOrder) {
            TableColumn("Code", value: \Cheat.d, comparator: .localizedStandard) { c in
                HStack(spacing: 4) {
                    Text(c.d).lineLimit(1).help(c.d)
                    if c.mine { Image(systemName: "person.fill").font(.caption2).foregroundStyle(.secondary).help("Your code") }
                }
            }.width(min: 160)
            TableColumn("ECU", value: \Cheat.ecu, comparator: .localizedStandard) { c in Text(c.ecu).foregroundStyle(.secondary) }
                .width(min: 70, ideal: 90)
            TableColumn("Series", value: \Cheat.seriesKey, comparator: .localizedStandard) { c in Text(c.series).foregroundStyle(.secondary) }
                .width(min: 50, ideal: 64)
        }
        .contextMenu(forSelectionType: String.self) { ids in
            if let c = rows.first(where: { $0.id == ids.first }) {
                Button("Edit…") { edit(c) }
                Button("Duplicate…") { editing = EditRequest(draft: CheatDraft(c, copy: true)) }
                Button("Copy Values") { copy(c) }
                Divider()
                Button("Remove…") { removing = c }
            }
        } primaryAction: { ids in
            if let c = rows.first(where: { $0.id == ids.first }) { edit(c) }
        }
        .overlay {
            if store.cheats == nil { ProgressView("Loading cheat codes…") }
            else if rows.isEmpty { ContentUnavailableView.search(text: search) }
        }
    }

    func edit(_ c: Cheat) { editing = EditRequest(draft: CheatDraft(c), replaces: c.id, original: c) }

    func copy(_ c: Cheat) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(c.text, forType: .string)
        store.status = "Copied."
    }

    @ViewBuilder
    func detail(_ c: Cheat?) -> some View {
        if let c {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(c.d).font(.title3.weight(.semibold)).textSelection(.enabled)
                    Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 4) {
                        meta("ECU", c.ecu)
                        meta("CAFD", c.cafd)
                        meta("Series", c.series)
                        meta("Author", c.author)
                        meta("Sheet", c.mine ? "My codes" : c.sheet)
                    }
                    .font(.callout)
                    Text("Set in the CAFD").font(.caption.weight(.semibold)).foregroundStyle(.secondary).textCase(.uppercase)
                    ForEach(Array(c.fn.enumerated()), id: \.offset) { _, f in
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(alignment: .firstTextBaseline) {
                                Text(f.name.isEmpty ? "Byte \(f.where.replacingOccurrences(of: "byte ", with: ""))" : f.name)
                                    .font(.callout.monospaced()).textSelection(.enabled)
                                Spacer()
                                Text(f.value).font(.callout.monospaced().weight(.semibold)).textSelection(.enabled)
                            }
                            Text([f.group.isEmpty ? "" : "Group \(f.group)", f.where].filter { !$0.isEmpty }.joined(separator: " · "))
                                .font(.caption).foregroundStyle(.secondary)
                        }
                        .padding(10)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(.quaternary.opacity(0.5), in: RoundedRectangle(cornerRadius: 8))
                    }
                    HStack {
                        Button { edit(c) } label: { Label("Edit…", systemImage: "pencil") }
                        Button { copy(c) } label: { Label("Copy Values", systemImage: "doc.on.doc") }
                        Spacer()
                        Button(role: .destructive) { removing = c } label: { Image(systemName: "trash") }
                            .help("Remove this code")
                    }
                    Text("Find these parameters in E-Sys's CAFD editor and set the values shown. Codes come from the community cheat sheets; check that they fit your car.")
                        .font(.caption).foregroundStyle(.secondary).lineLimit(6)
                }
                .padding(18)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        } else {
            ContentUnavailableView {
                Label("No Code Selected", systemImage: "list.bullet.rectangle")
            } description: {
                Text("Pick a code to see which values it sets, or add your own.")
            } actions: {
                Button("New Code…") { editing = EditRequest(draft: newDraft()) }
            }
        }
    }

    @ViewBuilder
    func meta(_ k: String, _ v: String) -> some View {
        if !v.trimmingCharacters(in: .whitespaces).isEmpty {
            GridRow {
                Text(k).foregroundStyle(.secondary)
                Text(v).textSelection(.enabled)
            }
        }
    }

    func chooseImport() {
        let panel = NSOpenPanel()
        panel.title = "Import Cheat Sheet"
        panel.message = "Choose FDL cheat sheets (.xml). They're copied to your cheat sheet folder."
        panel.prompt = "Import"
        panel.allowedContentTypes = [.xml]
        panel.allowsMultipleSelection = true
        if panel.runModal() == .OK {
            let urls = panel.urls
            Task { for u in urls { await store.cheatAction(["cheat-import", u.path]) } }
        }
    }
}

/// Add or change a cheat code: description, ECU, CAFD, series and the values it sets.
struct CheatEditor: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var dismiss
    @State var request: EditRequest
    var onSaved: (String?) -> Void
    @State private var problem: String?
    @State private var saving = false

    init(request: EditRequest, onSaved: @escaping (String?) -> Void) {
        _request = State(initialValue: request)
        self.onSaved = onSaved
    }

    var title: String { request.replaces == nil ? "New Cheat Code" : "Edit Cheat Code" }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(title).font(.headline).padding([.horizontal, .top], 20).padding(.bottom, 8)
            Form {
                Section {
                    TextField("Description", text: $request.draft.d, prompt: Text("Angel Eyes Brightness 100% DRL"))
                    TextField("ECU", text: $request.draft.ecu, prompt: Text("FEM_BODY"))
                    TextField("CAFD", text: $request.draft.cafd, prompt: Text("00000794"))
                    TextField("Series", text: $request.draft.series, prompt: Text("F020, F030 (optional)"))
                } footer: {
                    if let o = request.original, !o.mine {
                        Text("This code comes from \(o.sheet). Your changed version is saved in My codes, and the original is hidden.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
                Section {
                    Grid(alignment: .leading, horizontalSpacing: 8, verticalSpacing: 6) {
                        GridRow {
                            Text("Group"); Text("Start"); Text("End"); Text("Mask"); Text("Value"); Text("Parameter (optional)"); Text("")
                        }
                        .font(.caption).foregroundStyle(.secondary)
                        ForEach($request.draft.raw) { $r in
                            GridRow {
                                TextField("", text: $r.group, prompt: Text("3062")).frame(width: 58)
                                TextField("", text: $r.start, prompt: Text("68")).frame(width: 46)
                                TextField("", text: $r.end, prompt: Text("68")).frame(width: 46)
                                TextField("", text: $r.mask, prompt: Text("11111111b")).frame(width: 96)
                                TextField("", text: $r.value, prompt: Text("64")).frame(width: 90)
                                TextField("", text: $r.comment, prompt: Text("MAPPING_STANDL_V_L_PWM"))
                                Button {
                                    request.draft.raw.removeAll { $0.id == r.id }
                                    if request.draft.raw.isEmpty { request.draft.raw = [CheatRaw()] }
                                } label: { Image(systemName: "minus.circle") }
                                    .buttonStyle(.borderless)
                                    .help("Remove this value")
                            }
                            .textFieldStyle(.roundedBorder)
                            .labelsHidden()
                        }
                    }
                    Button {
                        var next = CheatRaw()
                        next.group = request.draft.raw.last?.group ?? ""
                        request.draft.raw.append(next)
                    } label: { Label("Add Value", systemImage: "plus") }
                        .buttonStyle(.borderless)
                } header: {
                    Text("Values to set")
                } footer: {
                    Text("Start and end are byte numbers in the group; the mask shows which bits the value uses. Values can be hex (64) or a name from the CAFD (Aktiv).")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            .formStyle(.grouped)
            HStack {
                if let problem {
                    Label(problem, systemImage: "exclamationmark.triangle.fill")
                        .foregroundStyle(.orange).font(.callout).lineLimit(3)
                }
                Spacer()
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction)
                Button(saving ? "Saving…" : "Save") { save() }
                    .keyboardShortcut(.defaultAction)
                    .buttonStyle(.borderedProminent)
                    .disabled(saving)
            }
            .padding(20)
        }
        .frame(width: 720, height: 600)
    }

    func save() {
        saving = true
        problem = nil
        Task {
            do {
                let id = try await store.saveCheat(request.draft, replaces: request.replaces)
                onSaved(id)
                dismiss()
            } catch {
                problem = error.localizedDescription
            }
            saving = false
        }
    }
}
