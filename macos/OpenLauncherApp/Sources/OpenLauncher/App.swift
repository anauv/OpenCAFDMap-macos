import AppKit
import SwiftUI

@main
struct OpenLauncherApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @State private var store = Store()
    @State private var engine = Engine()

    var body: some Scene {
        Window("OpenLauncher", id: "main") {
            ContentView()
                .environment(store)
                .environment(engine)
                .frame(minWidth: 1080, minHeight: 620)
                .task { await store.load(); engine.attachIfRunning() }
        }
        .defaultSize(width: 1180, height: 740)
        .windowResizability(.contentMinSize)   // not the content's ideal size: long lists would make the window huge
        .commands {
            CommandGroup(replacing: .newItem) {}
            CommandGroup(replacing: .help) {
                Button("OpenLauncher on GitHub") {
                    NSWorkspace.shared.open(URL(string: "https://github.com/anauv/OpenCAFDMap-macos")!)
                }
                Button("Show Activity Log") { NSWorkspace.shared.open(Backend.log) }
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

enum Page: String, CaseIterable, Identifiable {
    case esys = "E-Sys", cheats = "Cheat codes", settings = "Settings"
    var id: String { rawValue }
    var icon: String {
        switch self {
        case .esys: "car"
        case .cheats: "list.bullet.rectangle"
        case .settings: "gearshape"
        }
    }
}

/// What the sidebar shows: a launcher page or a vehicle screen (Features.swift).
enum Destination: Hashable {
    case page(Page)
    case feature(String)
}

struct ContentView: View {
    @Environment(Store.self) private var store
    @Environment(Engine.self) private var engine
    @State private var destination: Destination? = .page(.esys)

    var body: some View {
        @Bindable var store = store
        NavigationSplitView {
            VStack(spacing: 0) {
                List(selection: $destination) {
                    Section("Launcher") {
                        ForEach(Page.allCases) { p in
                            Label(p.rawValue, systemImage: p.icon).tag(Destination.page(p))
                        }
                    }
                    Section("Vehicle") {
                        ForEach(VehicleFeatures.all) { f in
                            Label(f.title, systemImage: f.symbol)
                                .foregroundStyle(f.wantsConnection && !engine.connected ? .secondary : .primary)
                                .tag(Destination.feature(f.id))
                        }
                    }
                }
                SidebarFooter()
            }
            .navigationSplitViewColumnWidth(220)
        } detail: {
            switch destination ?? .page(.esys) {
            case .page(.esys): ESysPage()
            case .page(.cheats): CheatsPage()
            case .page(.settings): SettingsPage()
            case .feature(let id): VehicleFeatures.feature(id)?.view() ?? AnyView(Text("Unknown screen"))
            }
        }
        .onChange(of: engine.requestedFeature) { _, id in
            if let id { destination = .feature(id); engine.requestedFeature = nil }
        }
        .sheet(item: Binding(get: { engine.state?.dialogs.first }, set: { _ in })) { d in
            EngineDialogSheet(dialog: d).environment(engine)
        }
        .alert("OpenLauncher", isPresented: Binding(get: { store.error != nil }, set: { if !$0 { store.error = nil } })) {
            Button("OK") { store.error = nil }
        } message: {
            Text(store.error ?? "")
        }
    }
}

struct SidebarFooter: View {
    @Environment(Store.self) private var store
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("OpenLauncher \(store.state?.versions.app ?? "")")
                .font(.caption).foregroundStyle(.secondary)
            Text("Not affiliated with or endorsed by BMW AG. BMW and E-Sys are trademarks of BMW AG.")
                .font(.caption2).foregroundStyle(.tertiary)
                .lineLimit(6)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
    }
}
