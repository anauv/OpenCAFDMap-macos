import AppKit
import SwiftUI

struct CheatsPage: View {
    @Environment(Store.self) private var store
    @State private var search = ""
    @State private var ecu = ""
    @State private var picked: String?

    var filtered: [Cheat] {
        let all = store.cheats?.codes ?? []
        let words = search.lowercased().split(separator: " ")
        return all.filter { c in
            (ecu.isEmpty || c.ecu == ecu) && words.allSatisfy { c.text.lowercased().contains($0) }
        }
    }

    var body: some View {
        let rows = filtered
        HSplitView {
            VStack(spacing: 0) {
                filterBar
                Divider()
                table(rows)
            }
            .frame(minWidth: 480, idealWidth: 620)
            detail(rows.first { $0.id == picked })
                .frame(minWidth: 280, idealWidth: 330, maxWidth: 460, maxHeight: .infinity)
        }
        .navigationTitle("Cheat codes")
        .navigationSubtitle(store.cheats.map { "\(rows.count) of \($0.codes.count) codes" } ?? "")
        .task { await store.loadCheats() }
    }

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
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
    }

    func table(_ rows: [Cheat]) -> some View {
            Table(rows, selection: $picked) {
                TableColumn("Code") { c in Text(c.d).lineLimit(1).help(c.d) }.width(min: 200, ideal: 340)
                TableColumn("ECU") { c in Text(c.ecu).foregroundStyle(.secondary) }.width(min: 70, ideal: 110)
                TableColumn("Series") { c in Text(c.series).foregroundStyle(.secondary) }.width(min: 50, ideal: 70)
            }
            .overlay {
                if store.cheats == nil { ProgressView("Loading cheat codes…") }
                else if rows.isEmpty { ContentUnavailableView.search(text: search) }
            }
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
                    }
                    .font(.callout)
                    Text("Set in the CAFD").font(.caption.weight(.semibold)).foregroundStyle(.secondary).textCase(.uppercase)
                    ForEach(Array(c.fn.enumerated()), id: \.offset) { _, f in
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(alignment: .firstTextBaseline) {
                                Text(f.name).font(.callout.monospaced()).textSelection(.enabled)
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
                    Button {
                        NSPasteboard.general.clearContents()
                        NSPasteboard.general.setString(c.text, forType: .string)
                        store.status = "Copied."
                    } label: { Label("Copy Values", systemImage: "doc.on.doc") }
                    Text("Find these parameters in E-Sys's CAFD editor and set the values shown. Codes come from the community cheat sheets; check that they fit your car.")
                        .font(.caption).foregroundStyle(.secondary).lineLimit(6)
                }
                .padding(18)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        } else {
            ContentUnavailableView("No Code Selected", systemImage: "list.bullet.rectangle",
                                   description: Text("Pick a code to see which values it sets."))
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
}
