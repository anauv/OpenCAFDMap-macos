import SwiftUI

// MARK: - Connection (esys/engine/connection.js)

struct ConnTarget: Codable, Hashable, Identifiable {
    let index: Int, project: String?, vehicleInfo: String?, label: String?, direct: Bool
    var id: Int { index }
    /// F056_26_03_550_V_004_000_000 -> "26-03-550"
    var iStep: String {
        let p = (project ?? "").split(separator: "_")
        return p.count >= 4 ? "\(p[1])-\(p[2])-\(p[3])" : (project ?? "")
    }
}

struct ConnOptions: Codable {
    let connected: Bool
    let targets: [ConnTarget]
    let selected: Int?
    let type: String?
    let url: String?
    let icomEthernet: String?
    let icomCan: String?
    let readParams: Bool?
}

struct ConnectionScreen: View {
    @Environment(Engine.self) private var engine
    @State private var options: ConnOptions?
    @State private var target: Int?
    @State private var type = "gateway_url"
    @State private var url = ""
    @State private var readParams = true
    @State private var search = ""
    @State private var working = false

    static let types: [(String, String)] = [("gateway_url", "Ethernet (ENET cable)"), ("icom_ethernet", "ICOM Ethernet"), ("icom_d_can", "ICOM D-CAN")]

    var body: some View {
        EngineScreen(title: "Connection", subtitle: "Connect to the car through its gateway. E-Sys does the connecting; the target is the vehicle series and I-step in your psdzdata.") {
            if engine.connected { connectedView } else { connectForm }
        }
        .task(id: engine.connected) { if !engine.connected { await load() } }
    }

    var connectedView: some View {
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment: .leading, spacing: 8) {
                Label("Connected", systemImage: "checkmark.circle.fill").font(.headline).foregroundStyle(.green)
                let c = engine.state?.connection
                Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 6) {
                    row("Vehicle", c?.vehicleInfo)
                    row("Target", c?.project)
                    row("Interface", c?.url)
                    row("I-step", c?.iStep)
                }
                ForEach(engine.state?.status ?? [], id: \.self) { Text($0).font(.caption).foregroundStyle(.secondary) }
            }
            .card()
            HStack {
                Button(role: .destructive) {
                    Task { working = true; await engine.run("conn.disconnect"); working = false }
                } label: { Label("Disconnect", systemImage: "xmark.circle") }
                .disabled(working)
                Spacer()
            }
            Spacer()
        }
        .padding(24)
    }

    @ViewBuilder func row(_ k: String, _ v: String?) -> some View {
        if let v, !v.isEmpty {
            GridRow { Text(k).foregroundStyle(.secondary); Text(v).textSelection(.enabled) }
        }
    }

    var filtered: [ConnTarget] {
        let t = options?.targets ?? []
        guard !search.isEmpty else { return t }
        return t.filter { ($0.project ?? "").localizedCaseInsensitiveContains(search) || ($0.vehicleInfo ?? "").localizedCaseInsensitiveContains(search) }
    }

    var connectForm: some View {
        HStack(alignment: .top, spacing: 0) {
            VStack(alignment: .leading, spacing: 8) {
                Text("Target").font(.headline)
                TextField("Search series or I-step", text: $search).textFieldStyle(.roundedBorder)
                List(selection: $target) {
                    ForEach(Dictionary(grouping: filtered, by: { $0.vehicleInfo ?? "?" }).sorted(by: { $0.key < $1.key }), id: \.key) { series, items in
                        Section(series) {
                            ForEach(items) { t in
                                HStack {
                                    Text(t.vehicleInfo ?? "").fontWeight(.medium)
                                    Text(t.iStep).foregroundStyle(.secondary).monospacedDigit()
                                    Spacer()
                                    if t.direct { Text("direct").font(.caption).foregroundStyle(.secondary) }
                                }
                                .tag(t.index)
                                .help(t.project ?? "")
                            }
                        }
                    }
                }
                .listStyle(.bordered(alternatesRowBackgrounds: true))
                .frame(minHeight: 120, maxHeight: .infinity)
                .overlay { if options == nil { ProgressView() } }
            }
            .frame(minWidth: 280, maxWidth: 360)
            .padding(20)
            Divider()
            Form {
                Section("Interface") {
                    Picker("Connect through", selection: $type) {
                        ForEach(Self.types, id: \.0) { Text($0.1).tag($0.0) }
                    }
                    TextField("Address", text: $url, prompt: Text("tcp://169.254.0.8:6801"))
                    Text(type == "gateway_url" ? "The car's gateway on your network, e.g. tcp://192.168.1.50:6801 or the ENET cable's link-local address." : "The ICOM's address.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                Section("Vehicle") {
                    Toggle("Read series and I-step from the car (VCM)", isOn: $readParams)
                }
                Section {
                    HStack {
                        Spacer()
                        Button {
                            Task { await connect() }
                        } label: {
                            if working { ProgressView().controlSize(.small) } else { Label("Connect", systemImage: "bolt.horizontal.fill") }
                        }
                        .buttonStyle(.borderedProminent).controlSize(.large)
                        .disabled(target == nil || url.isEmpty || working)
                    }
                }
            }
            .formStyle(.grouped)
            .frame(maxWidth: .infinity)
        }
    }

    func load() async {
        guard let o = await engine.run("conn.options", as: ConnOptions.self) else { return }
        options = o
        if target == nil, let s = o.selected, s >= 0 { target = s }
        type = o.type.flatMap { t in Self.types.contains { $0.0 == t } ? t : nil } ?? "gateway_url"
        url = (type == "icom_ethernet" ? o.icomEthernet : type == "icom_d_can" ? o.icomCan : o.url) ?? ""
        readParams = o.readParams ?? true
    }

    func connect() async {
        guard let target else { return }
        working = true
        defer { working = false }
        await engine.run("conn.connect", ["index": target, "type": type, "url": url, "readParams": readParams])
    }
}

// MARK: - Vehicle: FA and SVT (esys/engine/coding.js)

struct TreeNode: Codable, Hashable, Identifiable {
    let label: String
    let path: [Int]
    let count: Int
    let children: [TreeNode]?
    var id: [Int] { path }
}

struct CodingState: Codable, Hashable {
    let fa: String
    let faTree: [TreeNode]
    let svt: [TreeNode]
    let selected: [[Int]]
    let actions: [String: Bool]
    let connected: Bool
}

struct VehicleScreen: View {
    @Environment(Engine.self) private var engine
    @State private var cs: CodingState?

    var body: some View {
        EngineScreen(title: "Vehicle", subtitle: "The car's vehicle order (FA) and its control units (SVT), read by E-Sys.") {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        Button { Task { await act("readFa") } } label: { Label("Read FA", systemImage: "doc.text.magnifyingglass") }
                            .disabled(!(cs?.actions["readFa"] ?? false))
                        Button { Task { await act("readSvt") } } label: { Label("Read SVT", systemImage: "list.bullet.indent") }
                            .disabled(!(cs?.actions["readSvt"] ?? false))
                        Spacer()
                        Button { Task { await load() } } label: { Image(systemName: "arrow.clockwise") }.help("Refresh")
                    }
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Vehicle order (FA)").font(.headline)
                        if let fa = cs?.fa, !fa.isEmpty {
                            Text(fa).font(.callout.monospaced()).textSelection(.enabled)
                        }
                        if let t = cs?.faTree, !t.isEmpty {
                            OutlineGroup(t, children: \.children) { n in Text(n.label).font(.callout) }
                        } else {
                            Text(engine.connected ? "Not read yet." : "Connect to the car, then read the FA.").foregroundStyle(.secondary)
                        }
                    }
                    .card()
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Control units (SVT)").font(.headline)
                        if let svt = cs?.svt, !svt.isEmpty {
                            ForEach(svt) { n in Text(n.label).font(.callout).textSelection(.enabled) }
                        } else {
                            Text("Not read yet.").foregroundStyle(.secondary)
                        }
                    }
                    .card()
                }
                .padding(24)
            }
        }
        .task(id: engine.generation) { await load() }
    }

    func load() async { if engine.phase == .running { cs = await engine.run("coding.state", as: CodingState.self) } }
    func act(_ a: String) async { await engine.run("coding.run", ["action": a]); try? await Task.sleep(for: .seconds(1)); await load() }
}

// MARK: - Coding (esys/engine/coding.js)

struct NcdFile: Codable, Hashable, Identifiable {
    let path: String, name: String, modified: Double
    var id: String { path }
}

struct CodingScreen: View {
    @Environment(Engine.self) private var engine
    @State private var cs: CodingState?
    @State private var picked = Set<Int>()
    @State private var ncds: [NcdFile] = []
    @State private var confirm: String?

    var body: some View {
        EngineScreen(title: "Coding", subtitle: "Pick control units, read their coding data (NCD), edit it in the Coding Editor, then code it back. Coding writes to the car: E-Sys asks before it starts.") {
            HStack(alignment: .top, spacing: 0) {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("Control units").font(.headline)
                        Spacer()
                        Button { Task { await load() } } label: { Image(systemName: "arrow.clockwise") }.buttonStyle(.borderless)
                    }
                    List(selection: $picked) {
                        ForEach(Array((cs?.svt ?? []).enumerated()), id: \.offset) { i, n in
                            Text(n.label).font(.callout).tag(i)
                        }
                    }
                    .listStyle(.bordered(alternatesRowBackgrounds: true))
                .frame(minHeight: 120, maxHeight: .infinity)
                    .overlay {
                        if (cs?.svt ?? []).isEmpty {
                            Text("Read the SVT on the Vehicle screen first.").foregroundStyle(.secondary).padding()
                        }
                    }
                    HStack {
                        Button("Read Coding Data") { Task { await run("readCodingData") } }
                            .disabled(!(cs?.actions["readCodingData"] ?? false))
                        Spacer()
                        Button("Code NCD…") { confirm = "codeNcd" }
                            .disabled(!(cs?.actions["codeNcd"] ?? false))
                        Button("Code…") { confirm = "code" }
                            .disabled(!(cs?.actions["code"] ?? false))
                    }
                }
                .padding(20)
                .frame(minWidth: 380)
                Divider()
                VStack(alignment: .leading, spacing: 8) {
                    Text("Coding data (NCD)").font(.headline)
                    Text("The newest NCD files in E-Sys's data folder. Open one to edit it.").font(.caption).foregroundStyle(.secondary)
                    List(ncds) { f in
                        HStack {
                            VStack(alignment: .leading) {
                                Text(f.name).font(.callout)
                                Text(Date(timeIntervalSince1970: f.modified / 1000).formatted(date: .abbreviated, time: .shortened))
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                            Spacer()
                            Button("Edit") { Task { await open(f) } }
                        }
                    }
                    .listStyle(.bordered(alternatesRowBackgrounds: true))
                .frame(minHeight: 120, maxHeight: .infinity)
                }
                .padding(20)
                .frame(minWidth: 300)
            }
        }
        .task(id: engine.generation) { await load() }
        .onChange(of: picked) { _, new in Task { await engine.run("coding.select", ["ecus": Array(new).sorted()]) } }
        .confirmationDialog(confirmTitle, isPresented: Binding(get: { confirm != nil }, set: { if !$0 { confirm = nil } })) {
            Button(confirm == "code" ? "Code" : "Code NCD", role: .destructive) {
                if let c = confirm { Task { await run(c) } }
            }
        } message: {
            Text("This writes to the selected control units in the car (\(picked.count) selected). Keep the car's battery charged and don't disconnect while E-Sys codes.")
        }
    }

    var confirmTitle: String { confirm == "code" ? "Code the selected control units from the FA?" : "Code the selected control units with the edited NCD?" }

    func load() async {
        guard engine.phase == .running else { return }
        cs = await engine.run("coding.state", as: CodingState.self)
        if let cs { picked = Set(cs.selected.compactMap { $0.first }) }
        ncds = await engine.run("coding.ncds", ["limit": 100], as: [NcdFile].self) ?? []
    }
    func run(_ a: String) async { await engine.run("coding.run", ["action": a]) }
    func open(_ f: NcdFile) async {
        if await engine.run("fdl.open", ["file": f.path]) != nil { engine.requestedFeature = "fdl" }
    }
}

// MARK: - All E-Sys functions: anything without its own screen opens in E-Sys's window

struct EsysModule: Codable, Hashable, Identifiable {
    let id: String, title: String
    let section: String?, sectionTitle: String?
    let enabled: Bool
}

struct ModulesScreen: View {
    @Environment(Engine.self) private var engine
    @State private var modules: [EsysModule] = []

    static let sectionNames: [String: String] = [
        "module.section.comfort": "Comfort Mode", "module.section.expert": "Expert Mode", "module.section.editors": "Editors & Viewers",
        "module.section.data": "Data", "module.section.externalapps": "External Applications",
    ]

    var body: some View {
        EngineScreen(title: "All E-Sys Functions", subtitle: "Every function of this E-Sys. Those without a screen here open in E-Sys's own window; hide it again with the E-Sys Window button.") {
            List {
                ForEach(Dictionary(grouping: modules, by: { $0.section ?? "" }).sorted(by: { $0.key < $1.key }), id: \.key) { sec, items in
                    Section(Self.sectionNames[sec] ?? items.first?.sectionTitle ?? sec) {
                        ForEach(items.sorted { $0.title < $1.title }) { m in
                            HStack {
                                Text(m.title.isEmpty ? m.id : m.title)
                                Spacer()
                                Button("Open in E-Sys") {
                                    Task {
                                        if await engine.run("ui.open", ["id": m.id]) != nil { await engine.setClassic(true) }
                                    }
                                }
                                .disabled(!m.enabled)
                            }
                        }
                    }
                }
            }
            .listStyle(.inset(alternatesRowBackgrounds: true))
            .frame(minHeight: 120, maxHeight: .infinity)
        }
        .task(id: engine.phase == .running) {
            if engine.phase == .running { modules = await engine.run("ui.modules", as: [EsysModule].self) ?? [] }
        }
    }
}
