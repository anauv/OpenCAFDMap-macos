import AppKit
import SwiftUI

@main
struct OpenLauncherApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @State private var store = Store()

    var body: some Scene {
        Window("OpenLauncher", id: "main") {
            ContentView()
                .environment(store)
                .frame(minWidth: 1080, minHeight: 620)
                .task { await store.load() }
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

struct ContentView: View {
    @Environment(Store.self) private var store
    @State private var page: Page? = .esys

    var body: some View {
        @Bindable var store = store
        NavigationSplitView {
            VStack(spacing: 0) {
                List(selection: $page) {
                    Section("Launcher") {
                        ForEach(Page.allCases) { p in
                            Label(p.rawValue, systemImage: p.icon).tag(p)
                        }
                    }
                }
                SidebarFooter()
            }
            .navigationSplitViewColumnWidth(220)
        } detail: {
            switch page ?? .esys {
            case .esys: ESysPage()
            case .cheats: CheatsPage()
            case .settings: SettingsPage()
            }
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
