import SwiftUI

// MARK: - Vehicle screens: one entry per E-Sys function the app has its own screen for
//
// Adding a function = one engine module (esys/engine/<name>.js, its ops) + one view file here + one line below.
// Anything without a screen yet stays reachable through "All E-Sys Functions", which opens it in E-Sys's own window.

struct VehicleFeature: Identifiable, Hashable {
    let id: String
    let title: String
    let symbol: String
    /// Shown greyed out (still usable) until a car is connected.
    let wantsConnection: Bool
    let view: @MainActor () -> AnyView

    static func == (a: VehicleFeature, b: VehicleFeature) -> Bool { a.id == b.id }
    func hash(into h: inout Hasher) { h.combine(id) }
}

enum VehicleFeatures {
    static let all: [VehicleFeature] = [
        VehicleFeature(id: "connection", title: "Connection", symbol: "cable.connector", wantsConnection: false) { AnyView(ConnectionScreen()) },
        VehicleFeature(id: "vehicle", title: "Vehicle (FA / SVT)", symbol: "car.side", wantsConnection: true) { AnyView(VehicleScreen()) },
        VehicleFeature(id: "coding", title: "Coding", symbol: "cpu", wantsConnection: true) { AnyView(CodingScreen()) },
        VehicleFeature(id: "fdl", title: "Coding Editor", symbol: "slider.horizontal.3", wantsConnection: false) { AnyView(FDLScreen()) },
        VehicleFeature(id: "modules", title: "All E-Sys Functions", symbol: "square.grid.2x2", wantsConnection: false) { AnyView(ModulesScreen()) },
    ]
    static func feature(_ id: String) -> VehicleFeature? { all.first { $0.id == id } }
}

// MARK: - Shared pieces

/// Every vehicle screen sits in this: it starts the engine when needed and shows the screen's errors.
struct EngineScreen<Content: View>: View {
    @Environment(Store.self) private var store
    @Environment(Engine.self) private var engine
    let title: String
    let subtitle: String
    @ViewBuilder var content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(title).font(.title2.weight(.semibold))
                    Text(subtitle).font(.callout).foregroundStyle(.secondary).lineLimit(2)
                }
                Spacer()
                if engine.phase == .running { ConnectionPill() }
            }
            .padding(.horizontal, 24).padding(.top, 20).padding(.bottom, 14)
            Divider()
            Group {
                switch engine.phase {
                case .running: content()
                default: EngineStart()
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .alert("E-Sys", isPresented: Binding(get: { engine.lastError != nil }, set: { if !$0 { engine.lastError = nil } })) {
            Button("OK") { engine.lastError = nil }
        } message: {
            Text(engine.lastError ?? "")
        }
        .toolbar {
            if engine.phase == .running {
                ToolbarItem {
                    Toggle(isOn: Binding(get: { engine.classic }, set: { on in Task { await engine.setClassic(on) } })) {
                        Label("E-Sys Window", systemImage: "macwindow")
                    }
                    .help("Show E-Sys's own window, for functions the app has no screen for yet")
                }
            }
        }
    }
}

struct ConnectionPill: View {
    @Environment(Engine.self) private var engine
    var body: some View {
        let on = engine.connected
        HStack(spacing: 6) {
            Circle().fill(on ? Color.green : Color.secondary.opacity(0.5)).frame(width: 8, height: 8)
            Text(on ? (engine.state?.connection?.vehicleInfo.map { "Connected · \($0)" } ?? "Connected") : "Not connected")
                .font(.callout)
        }
        .padding(.horizontal, 10).padding(.vertical, 5)
        .background(.quaternary.opacity(0.6), in: Capsule())
    }
}

/// Shown while the engine isn't running.
struct EngineStart: View {
    @Environment(Store.self) private var store
    @Environment(Engine.self) private var engine

    var body: some View {
        VStack(spacing: 14) {
            Spacer()
            Image(systemName: "car.side").font(.system(size: 44, weight: .light)).foregroundStyle(.secondary)
            Text("E-Sys runs in the background").font(.title3.weight(.semibold))
            Text("These screens use E-Sys as their engine: every check, question and coding step is E-Sys's own. Its window stays hidden; you can show it at any time.")
                .multilineTextAlignment(.center).foregroundStyle(.secondary).frame(maxWidth: 460)
            if let s = store.state {
                Text(s.combo).font(.callout).foregroundStyle(.secondary)
            }
            switch engine.phase {
            case .starting(let msg):
                ProgressView().controlSize(.small)
                Text(msg).font(.callout).foregroundStyle(.secondary).lineLimit(2).frame(maxWidth: 460)
            case .failed(let msg):
                Text(msg).font(.callout).foregroundStyle(.red).multilineTextAlignment(.center).frame(maxWidth: 460)
                startButton
            default:
                startButton
            }
            if store.state?.running == true {
                Text("E-Sys is already open in its own window. Close it first, or keep using that window.")
                    .font(.caption).foregroundStyle(.orange)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .padding(24)
    }

    var startButton: some View {
        Button {
            Task { await engine.start(store) }
        } label: {
            Label("Start E-Sys", systemImage: "play.fill").frame(minWidth: 140)
        }
        .controlSize(.large)
        .buttonStyle(.borderedProminent)
        .disabled(!(store.state?.ready ?? false))
        .help(store.state?.ready == true ? "" : "Pick an E-Sys and psdzdata that are ready on the E-Sys page first")
    }
}

/// E-Sys's own questions, messages and progress windows, shown natively.
struct EngineDialogSheet: View {
    @Environment(Engine.self) private var engine
    let dialog: EngineDialog

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: icon).font(.system(size: 28)).foregroundStyle(tint)
                VStack(alignment: .leading, spacing: 6) {
                    Text(dialog.title.isEmpty ? "E-Sys" : dialog.title).font(.headline)
                    ScrollView {
                        Text(dialog.text).font(.callout).textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(maxHeight: 260)
                }
            }
            if let p = dialog.progress {
                if p.indeterminate || p.max <= 0 {
                    ProgressView().progressViewStyle(.linear)
                } else {
                    ProgressView(value: Double(p.value), total: Double(p.max))
                }
                if let t = p.text, !t.isEmpty { Text(t).font(.caption).foregroundStyle(.secondary) }
            }
            HStack {
                Spacer()
                ForEach(Array(dialog.buttons.enumerated()), id: \.offset) { i, b in
                    let title = b.text.trimmingCharacters(in: .whitespaces)
                    Button(title) { Task { await engine.answer(dialog, b.text) } }
                        .disabled(!b.enabled)
                        .keyboardShortcut(i == 0 ? .defaultAction : nil)
                }
            }
        }
        .padding(20)
        .frame(width: 500)
    }

    var icon: String {
        let t = dialog.title.lowercased()
        if t.contains("error") || t.contains("fehler") { return "xmark.octagon.fill" }
        if t.contains("warn") { return "exclamationmark.triangle.fill" }
        if dialog.progress != nil { return "hourglass" }
        return "info.circle.fill"
    }
    var tint: Color {
        switch icon {
        case "xmark.octagon.fill": .red
        case "exclamationmark.triangle.fill": .orange
        default: .accentColor
        }
    }
}

extension View {
    /// Card look used by the vehicle screens.
    func card() -> some View {
        padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(.background.secondary, in: RoundedRectangle(cornerRadius: 10))
            .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(.separator.opacity(0.6)))
    }
}

/// "wert_01 aktiv [default]" -> "aktiv"
func valueShort(_ s: String?) -> String {
    guard var v = s, !v.isEmpty else { return "" }
    if let r = v.range(of: #"^\*?\s*wert_\d+\s+"#, options: .regularExpression) { v.removeSubrange(r) }
    if let r = v.range(of: #"\s*\[[^\]]*\]$"#, options: .regularExpression) { v.removeSubrange(r) }
    return v
}

/// Green for aktiv, grey for nicht_aktiv, neutral for anything else.
struct ValuePill: View {
    let value: String
    var body: some View {
        let v = value.lowercased()
        let on = v == "aktiv" || v == "active" || v == "an" || v == "ein"
        let off = v.hasPrefix("nicht") || v == "inactive" || v == "aus"
        Text(value.isEmpty ? "–" : value)
            .font(.caption.weight(.medium))
            .lineLimit(1)
            .padding(.horizontal, 7).padding(.vertical, 2)
            .foregroundStyle(on ? Color.green : off ? Color.secondary : Color.primary)
            .background((on ? Color.green : Color.secondary).opacity(on ? 0.16 : 0.12), in: Capsule())
    }
}
