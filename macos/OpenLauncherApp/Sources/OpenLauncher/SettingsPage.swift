import AppKit
import SwiftUI

struct SettingsPage: View {
    @Environment(Store.self) private var store

    func toggle(_ key: String, _ path: KeyPath<Settings, Bool>) -> Binding<Bool> {
        Binding(get: { store.state?.settings[keyPath: path] ?? false },
                set: { v in Task { await store.setOption(key, v) } })
    }

    var body: some View {
        Form {
            Section {
                LabeledContent("E-Sys data folder") {
                    HStack {
                        Text(store.state?.settings.dataDir ?? "").foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                        Button("Choose…") { chooseData() }
                    }
                }
            } footer: {
                Text("Where E-Sys keeps CAF, FA and SVT files. E-Sys's own settings still point at Windows paths; OpenLauncher starts it with this folder instead and leaves the file unchanged.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("When E-Sys starts") {
                Toggle(isOn: toggle("launch_labels", \.launch_labels)) {
                    Text("Readable names in CAFDs")
                    Text("Each CAFD version is labelled once, the first time you open it, and kept for next time.")
                }
                Toggle(isOn: Binding(get: { store.state?.settings.launch_mac_theme ?? true },
                                     set: { v in Task { await store.setOption("launch_mac_theme", v) } })) {
                    Text("Modern look")
                    Text("E-Sys in a clean macOS style, light or dark like your Mac.")
                }
                Toggle(isOn: toggle("launch_mac_dialogs", \.launch_mac_dialogs)) {
                    Text("Finder open and save dialogs")
                }
                Toggle(isOn: toggle("launch_mac_menubar", \.launch_mac_menubar)) {
                    Text("Menu bar at the top of the screen")
                }
                Toggle(isOn: toggle("launch_backup", \.launch_backup)) {
                    Text("Back up FA and SVT when reading a car")
                }
                Toggle(isOn: toggle("english", \.english)) {
                    Text("E-Sys in English")
                }
            }
            Section("Updates") {
                LabeledContent {
                    if let u = store.defsUpdate, u.available {
                        Button("Update to \(u.latest ?? "")") { Task { await store.updateDefinitions() } }.disabled(store.busy)
                    } else if store.defsUpdate != nil {
                        Text("Up to date").foregroundStyle(.secondary)
                    } else { ProgressView().controlSize(.small) }
                } label: {
                    Text("Labels and cheat codes")
                    Text(store.state?.versions.defs ?? "")
                }
                LabeledContent {
                    if let u = store.appUpdate, u.available {
                        Button("Download \(u.latest ?? "")") { Task { await store.downloadApp() } }
                    } else if store.appUpdate != nil {
                        Text("Up to date").foregroundStyle(.secondary)
                    } else { ProgressView().controlSize(.small) }
                } label: {
                    Text("OpenLauncher")
                    Text(store.state?.versions.app ?? "")
                }
            }
        }
        .formStyle(.grouped)
        .navigationTitle("Settings")
        .navigationSubtitle(store.status)
        .task { if store.defsUpdate == nil { await store.checkUpdates() } }
    }

    func chooseData() {
        let panel = NSOpenPanel()
        panel.title = "E-Sys data folder"
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.canCreateDirectories = true
        panel.prompt = "Choose"
        if panel.runModal() == .OK, let u = panel.url { Task { await store.dataDir(u) } }
    }
}
