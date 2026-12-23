import AppKit
import SwiftUI
import UniformTypeIdentifiers

struct ESysPage: View {
    @Environment(Store.self) private var store
    @State private var trashing: ESys?
    @State private var trashingPsdz: Psdz?
    @State private var dropping = false

    var body: some View {
        @Bindable var store = store
        VStack(spacing: 0) {
            VStack(alignment: .leading, spacing: 10) {
                    header("E-Sys", subtitle: "Pick the E-Sys to start. Import copies one into OpenLauncher's own folder, from a folder, an archive or the Windows installer; you can also drop it here.")
                    esysTable
                    header("psdzdata", subtitle: "Add a psdzdata folder or archive. Each gets a recommended E-Sys and, with Names ready, the names of all its CAFDs at once.")
                        .padding(.top, 14)
                    psdzTable
                    Spacer(minLength: 0)
            }
            .padding(20)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
            Divider()
            launchBar
        }
        .navigationTitle("E-Sys")
        .navigationSubtitle(store.subtitle)
        .toolbar {
            ToolbarItemGroup {
                Button { chooseImport() } label: { Label("Import E-Sys…", systemImage: "square.and.arrow.down") }
                    .help("Import E-Sys from a folder, an archive (.zip, .7z, .rar) or the Windows installer (.exe)")
                Button { choosePsdz() } label: { Label("Add psdzdata…", systemImage: "folder.badge.plus") }
                    .help("Add psdzdata from a folder or an archive (.zip, .7z, .rar)")
            }
        }
        .dropDestination(for: URL.self) { urls, _ in
            guard let u = urls.first else { return false }
            let fm = FileManager.default
            let isPsdz = ["", "psdzdata"].contains { fm.fileExists(atPath: u.appendingPathComponent($0).appendingPathComponent("swe/cafd").path) }
            Task { if isPsdz { await store.addPsdz(u) } else { await store.importSource(u) } }
            return true
        } isTargeted: { dropping = $0 }
        .overlay {
            if dropping {
                RoundedRectangle(cornerRadius: 12).strokeBorder(Color.accentColor, style: StrokeStyle(lineWidth: 3, dash: [8]))
                    .padding(8).allowsHitTesting(false)
            }
        }
        .sheet(isPresented: $store.importing) { ImportSheet() }
        .sheet(item: $store.pickDrive) { src in DrivePicker(source: src) }
        .confirmationDialog("Move \(trashing?.name ?? "") to the Trash?", isPresented: Binding(
            get: { trashing != nil }, set: { if !$0 { trashing = nil } }), presenting: trashing) { e in
            Button("Move to Trash", role: .destructive) { Task { await store.removeEsys(e, trash: true) } }
        } message: { e in
            Text("This removes OpenLauncher's imported copy at \(e.short), with your favorites and settings for it. You can get it back from the Trash.")
        }
        .confirmationDialog("Move \(trashingPsdz?.name ?? "") to the Trash?", isPresented: Binding(
            get: { trashingPsdz != nil }, set: { if !$0 { trashingPsdz = nil } }), presenting: trashingPsdz) { p in
            Button("Move to Trash", role: .destructive) { Task { await store.removePsdz(p, trash: true) } }
        } message: { p in
            Text("This removes OpenLauncher's copy at \(p.short). You can get it back from the Trash.")
        }
    }

    func header(_ title: String, subtitle: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.title2.weight(.semibold))
            Text(subtitle).font(.callout).foregroundStyle(.secondary)
        }
    }

    // MARK: E-Sys list

    var esysSelection: Binding<String?> {
        Binding(get: { store.state?.selEsys }, set: { v in if let v { Task { await store.select(esys: v) } } })
    }

    var esysTable: some View {
        let rows = store.state?.esys ?? []
        return Table(rows, selection: esysSelection) {
            TableColumn("") { e in Radio(on: e.path == store.state?.selEsys) }.width(18)
            TableColumn("Version") { e in
                VStack(alignment: .leading, spacing: 1) {
                    Text(e.name).fontWeight(.medium)
                    Text(e.how ?? "").font(.caption).foregroundStyle(.secondary)
                }
            }.width(min: 120, ideal: 150)
            TableColumn("Released") { e in Text(e.released ?? "—").foregroundStyle(e.approx == true ? .secondary : .primary) }
                .width(min: 80, ideal: 100)
            TableColumn("Location") { e in Text(e.short).lineLimit(1).truncationMode(.middle).foregroundStyle(.secondary).help(e.path) }
            TableColumn("With this psdzdata") { e in FitBadge(fit: e.ok ? e.fit : "bad", text: e.fitText) }
                .width(min: 110, ideal: 130)
        }
        .contextMenu(forSelectionType: String.self) { ids in
            if let e = rows.first(where: { $0.path == ids.first }) {
                Button("Show in Finder") { Store.reveal(e.path) }
                Divider()
                Button("Remove from List") { Task { await store.removeEsys(e) } }
                if e.managed { Button("Move to Trash…") { trashing = e } }
            }
        }
        .frame(height: tableHeight(rows.count))
        .overlay { if rows.isEmpty { empty("No E-Sys yet", "Import one, or drop an E-Sys folder, archive or installer here.") } }
    }

    // MARK: psdzdata list

    var psdzSelection: Binding<String?> {
        Binding(get: { store.state?.selPsdz }, set: { v in if let v { Task { await store.select(psdz: v) } } })
    }

    var psdzTable: some View {
        let rows = store.state?.psdz ?? []
        return Table(rows, selection: psdzSelection) {
            TableColumn("") { p in Radio(on: p.path == store.state?.selPsdz) }.width(18)
            TableColumn("Version") { p in
                VStack(alignment: .leading, spacing: 1) {
                    Text(p.name).fontWeight(.medium)
                    Text(p.kind ?? "").font(.caption).foregroundStyle(.secondary)
                }
            }.width(min: 120, ideal: 150)
            TableColumn("Data up to") { p in Text(p.until ?? "—") }.width(min: 80, ideal: 110)
            TableColumn("Recommended") { p in Text(p.recommended) }.width(min: 120, ideal: 150)
            TableColumn("Location") { p in Text((p.drive.map { $0 == "This Mac" ? "" : "\($0): " } ?? "") + p.short).lineLimit(1).truncationMode(.middle).foregroundStyle(.secondary).help(p.path) }
            TableColumn("Names ready") { p in
                if p.ok { NamesReady(psdz: p) }
                else { Text(p.problem ?? "Incomplete").foregroundStyle(.orange).help(p.problem ?? "") }
            }.width(min: 130, ideal: 140)
        }
        .contextMenu(forSelectionType: String.self) { ids in
            if let p = rows.first(where: { $0.path == ids.first }) {
                Button("Show in Finder") { Store.reveal(p.path) }
                if let l = store.labels?.psdz[p.path], l.bytes > 0 {
                    Button("Delete Names (\(Int64(l.bytes).formatted(.byteCount(style: .file))))") {
                        Task { await store.updateLabels("--delete", p.path) }
                    }
                }
                Divider()
                Button("Remove from List") { Task { await store.removePsdz(p) } }
                if p.managed == true { Button("Move to Trash…") { trashingPsdz = p } }
            }
        }
        .frame(height: tableHeight(rows.count))
        .overlay { if rows.isEmpty { empty("No psdzdata yet", "Add the psdzdata folder on this Mac.") } }
    }

    func tableHeight(_ n: Int) -> CGFloat { CGFloat(max(n, 1)) * 44 + 34 }

    func empty(_ title: String, _ text: String) -> some View {
        VStack(spacing: 2) {
            Text(title).font(.headline)
            Text(text).font(.callout).foregroundStyle(.secondary)
        }.padding(.top, 24)
    }

    // MARK: Launch bar

    var launchBar: some View {
        HStack(alignment: .center, spacing: 16) {
            if let a = store.state?.advice, !a.text.isEmpty {
                Label {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(a.text).lineLimit(3).frame(maxWidth: 560, alignment: .leading)
                        if let better = a.better, let name = a.betterName {
                            Button("Use \(name)") { Task { await store.select(esys: better) } }.controlSize(.small)
                        }
                    }
                } icon: {
                    Image(systemName: a.level == "warn" ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
                        .foregroundStyle(a.level == "warn" ? .orange : .green)
                }
                .font(.callout)
            }
            Spacer(minLength: 12)
            VStack(alignment: .trailing, spacing: 4) {
                Button {
                    Task { await store.launch() }
                } label: {
                    Label(store.busy ? "Starting…" : "Launch E-Sys", systemImage: "play.fill").frame(minWidth: 130)
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .keyboardShortcut(.defaultAction)
                .disabled(!(store.state?.ready ?? false) || store.busy)
                Text(store.state?.combo ?? "").font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(.horizontal, 20)
        .padding(.vertical, 14)
        .background(.bar)
    }

    // MARK: Panels

    func chooseImport() {
        let panel = NSOpenPanel()
        panel.title = "Import E-Sys"
        panel.message = "Choose an E-Sys folder, an archive (.zip, .7z, .rar) or the Windows installer (.exe)."
        panel.prompt = "Import"
        panel.canChooseFiles = true
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let u = panel.url { Task { await store.importSource(u) } }
    }

    func choosePsdz() {
        let panel = NSOpenPanel()
        panel.title = "Add psdzdata"
        panel.message = "Choose a psdzdata folder or an archive (.zip, .7z, .rar). OpenLauncher copies it into its own folder."
        panel.prompt = "Add"
        panel.canChooseFiles = true
        panel.canChooseDirectories = true
        if panel.runModal() == .OK, let u = panel.url { Task { await store.addPsdz(u) } }
    }
}

struct Radio: View {
    let on: Bool
    var body: some View {
        Image(systemName: on ? "largecircle.fill.circle" : "circle")
            .foregroundStyle(on ? Color.accentColor : .secondary)
            .imageScale(.medium)
    }
}

/// The switch for one psdzdata's names, and what has come of it.
struct NamesReady: View {
    @Environment(Store.self) private var store
    let psdz: Psdz

    var body: some View {
        let l = store.labels?.psdz[psdz.path]
        let run = store.labelProgress
        let mine = l?.on == true && run != nil && run?.id == l?.id
        let count = l.flatMap { run?.psdz?[$0.id] }
        HStack(spacing: 8) {
            Toggle("Names ready", isOn: Binding(get: { l?.on ?? false }, set: { v in Task { await store.setLabels(psdz, on: v) } }))
                .labelsHidden().toggleStyle(.switch).controlSize(.mini)
                .disabled(l == nil)
            VStack(alignment: .leading, spacing: 3) {
                if mine {
                    Text((run?.fraction ?? 0).formatted(.percent.precision(.fractionLength(0)))).foregroundStyle(.secondary)
                    ProgressView(value: run?.fraction ?? 0).controlSize(.mini).frame(width: 80)
                } else if let l, l.on {
                    if !l.problem.isEmpty {
                        Text("Stopped").foregroundStyle(.orange)
                    } else if l.ready + l.failed < l.total {
                        Text(run == nil ? "\(l.ready.formatted()) of \(l.total.formatted())" : "Waiting").foregroundStyle(.secondary)
                    } else {
                        Text("\(l.ready.formatted()) CAFDs")
                        Text(Int64(l.bytes).formatted(.byteCount(style: .file))).font(.caption).foregroundStyle(.secondary)
                    }
                } else {
                    Text("Off").foregroundStyle(.secondary)
                }
            }
            .monospacedDigit()
        }
        .help(help(l, mine ? run : nil, count))
    }

    func help(_ l: Labels?, _ run: LabelProgress?, _ count: LabelProgress.Count?) -> String {
        guard let l else { return "" }
        if let run, let count {
            let left = run.left.map { $0 < 90 ? ", about a minute left" : ", about \(Int(($0 / 60).rounded())) minutes left" } ?? ""
            return "\(count.done.formatted()) of \(count.total.formatted()) CAFDs ready\(left). It goes on when you close OpenLauncher."
        }
        if !l.problem.isEmpty && l.on { return l.problem }
        var s = "Makes the names of all \(l.total.formatted()) CAFDs in this psdzdata now and keeps them in its folder, instead of making them when you open a CAFD."
        if l.failed > 0 { s += " \(l.failed.formatted()) can't be read." }
        if l.cloud > 0 { s += " \(l.cloud.formatted()) are only in iCloud and are skipped." }
        return s
    }
}

struct FitBadge: View {
    let fit: String, text: String
    var color: Color {
        switch fit {
        case "good": .green
        case "ok": .blue
        case "old", "bad": .orange
        default: .secondary
        }
    }
    var body: some View {
        Text(text)
            .font(.caption.weight(.medium))
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(color.opacity(0.15), in: Capsule())
            .foregroundStyle(color)
            .help(text)
    }
}

struct ImportSheet: View {
    @Environment(Store.self) private var store
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(store.importTitle).font(.headline)
            ScrollView {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(store.importLines.enumerated()), id: \.offset) { _, l in
                        Text(l).font(.callout).textSelection(.enabled)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(height: 120)
            HStack {
                if store.importDone == nil {
                    ProgressView().controlSize(.small)
                    Text(store.importTitle == "Add psdzdata" ? "Copying psdzdata can take several minutes."
                                                             : "Unpacking can take a minute.")
                        .font(.callout).foregroundStyle(.secondary)
                } else if let d = store.importDone, !d.isEmpty {
                    Label(d, systemImage: "checkmark.circle.fill").foregroundStyle(.green)
                }
                Spacer()
                Button("Done") { store.importing = false }
                    .keyboardShortcut(.defaultAction)
                    .disabled(store.importDone == nil)
            }
        }
        .padding(20)
        .frame(width: 460)
    }
}

/// Which drive the psdzdata goes to: this Mac (~/OpenLauncher/psdzdata) or a connected SD card or disk.
struct DrivePicker: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var dismiss
    let source: PsdzSource
    @State private var choice: String = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Where should \(source.url.lastPathComponent) go?").font(.headline)
            Text("OpenLauncher copies the psdzdata into its own folder on the drive you pick. The original stays where it is.")
                .font(.callout).foregroundStyle(.secondary).lineLimit(3)
            VStack(spacing: 0) {
                ForEach(source.drives) { d in
                    Button { choice = d.store } label: {
                        HStack(spacing: 10) {
                            Radio(on: choice == d.store)
                            Image(systemName: d.home ? "laptopcomputer" : "externaldrive")
                                .frame(width: 22).foregroundStyle(.secondary)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(d.name)
                                Text(d.store.replacingOccurrences(of: NSHomeDirectory(), with: "~"))
                                    .font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                            }
                            Spacer()
                            Text(d.freeText).font(.callout).foregroundStyle(.secondary).monospacedDigit()
                        }
                        .padding(.vertical, 8).padding(.horizontal, 10)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    if d.id != source.drives.last?.id { Divider() }
                }
            }
            .background(.quaternary.opacity(0.4), in: RoundedRectangle(cornerRadius: 8))
            HStack {
                Spacer()
                Button("Cancel", role: .cancel) { dismiss() }.keyboardShortcut(.cancelAction)
                Button("Copy") {
                    guard let d = source.drives.first(where: { $0.store == choice }) else { return }
                    dismiss()
                    Task { await store.addPsdz(source.url, to: d) }
                }
                .keyboardShortcut(.defaultAction)
                .disabled(choice.isEmpty)
            }
        }
        .padding(20)
        .frame(width: 480)
        .onAppear { choice = source.drives.first?.store ?? "" }
    }
}
