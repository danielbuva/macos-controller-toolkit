import SwiftUI

struct WorkspaceView: View {
    @ObservedObject var model: Workspace
    @StateObject private var devices = Devices()
    private enum Change: String, Identifiable {
        case apply, restore, recover
        var id: String { rawValue }
        var action: String {
            switch self {
            case .apply: return "Apply Patch"
            case .restore: return "Restore Originals"
            case .recover: return "Recover"
            }
        }
    }
    @State private var pending: Change?
    @State private var reportCopied = false
    @State private var showRuntimeSetup = false
    var body: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: 0) {
                ScrollView {
                    VStack(alignment: .leading, spacing: 3) {
                        sidebarHeading("Games")
                        ForEach(model.games) { game in
                            row(game.title, "gamecontroller", .game(game.id), caption: gameCaption(game))
                        }
                        sidebarHeading("Workbench").padding(.top, 14)
                        row("Controller monitor", "waveform.path.ecg", .devices)
                        row("Installation demo", "play.rectangle", .demo)
                    }.padding(10)
                }
                Divider()
                HStack {
                    Button { Task { await model.reload() } } label: { Label("Rescan", systemImage: "arrow.clockwise") }
                        .buttonStyle(.borderless).disabled(model.busy != nil).accessibilityHint("Scan configured Steam libraries again")
                    Spacer()
                    if !model.runtimeReady && !Engine.usesOverride {
                        Button("Set Up Patching…") { showRuntimeSetup = true }
                            .buttonStyle(.borderless).disabled(model.busy != nil)
                    }
                    Button { model.setup() } label: { Image(systemName: "questionmark.circle") }
                        .buttonStyle(.borderless).accessibilityLabel("Setup instructions").help("Setup instructions")
                }.padding(.horizontal, 16).padding(.vertical, 11)
            }
            .frame(maxHeight: .infinity)
            .background(Color(nsColor: .controlBackgroundColor))
            .frame(minWidth: 185, idealWidth: 210, maxWidth: 260)

            ScrollView {
                VStack(alignment: .leading, spacing: 19) {
                    switch model.page {
                    case .game:
                        if let game = model.game { gameView(game) }
                    case .devices:
                        DeviceView(devices: devices)
                    default:
                        demoView
                    }
                    if let busy = model.busy {
                        HStack { ProgressView().controlSize(.small); Text(busy) }.foregroundStyle(.secondary)
                    }
                    if let issue = model.issue {
                        Divider()
                        Label("Action needed", systemImage: "exclamationmark.triangle").font(.headline)
                        Text(issue).textSelection(.enabled)
                        HStack {
                            if !Engine.usesOverride {
                                Button("Set Up Patching…") { showRuntimeSetup = true }.disabled(model.busy != nil)
                            }
                            Button("Setup Instructions") { model.setup() }
                        }
                    }
                    if let result = model.result {
                        Label(result, systemImage: "checkmark.circle").textSelection(.enabled)
                    }
                }
                .padding(24).frame(maxWidth: 720, alignment: .leading).frame(maxWidth: .infinity, alignment: .leading)
            }
            .background(Color(nsColor: .windowBackgroundColor))
        }
        .alert("Set up game patching", isPresented: $showRuntimeSetup) {
            Button("Install Dependencies") { model.installRuntime() }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("Controller Toolkit uses an installed copy of Python to download and verify the required packages from PyPI. The packages are stored in your user account.")
        }
        .onChange(of: model.page) { page in
            model.select()
            if page == .devices { devices.start() } else { devices.stop() }
        }
        .sheet(isPresented: Binding(get: { model.reportText != nil }, set: { if !$0 { model.reportText = nil } })) {
            VStack(alignment: .leading, spacing: 14) {
                heading("Compatibility report", "Review these details, then copy them into a compatibility issue.")
                ScrollView { Text(model.reportText ?? "").font(.system(.caption, design: .monospaced)).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading) }
                HStack {
                    Button("Close") { model.reportText = nil }
                    Link("Open Issue Form", destination: URL(string: "https://github.com/danielbuva/macos-controller-toolkit/issues/new?template=compatibility.yml")!)
                    Spacer()
                    Button(reportCopied ? "Copied" : "Copy Report") {
                        if let report = model.reportText {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(report, forType: .string)
                            reportCopied = true
                        }
                    }.keyboardShortcut(.defaultAction)
                }
            }.padding(24).frame(width: 480, height: 360).onAppear { reportCopied = false }
        }
        .alert(item: $pending) { change in
            Alert(title: Text(change.action + "?"),
                  message: Text("Quit the game and pause Steam updates for this installation.\n\n" + (model.selectedRoot ?? "")),
                  primaryButton: .default(Text(change.action)) {
                      if let game = model.game, let root = model.selectedRoot { model.perform(change.rawValue, game: game, root: root) }
                  }, secondaryButton: .cancel())
        }
    }

    private func sidebarHeading(_ label: String) -> some View {
        Text(label).font(.caption.weight(.semibold)).foregroundStyle(.secondary)
            .padding(.leading, 8).padding(.bottom, 4).accessibilityAddTraits(.isHeader)
    }

    private func gameCaption(_ game: Game) -> String {
        if game.availability == "research" { return "Research profile" }
        let count = model.roots(game).count
        if count > 1 { return "\(count) installations" }
        switch model.lastInspection(game)?.state {
        case "original": return "Original files"
        case "patched": return "Patch installed"
        case "interrupted": return "Recovery required"
        case "modified": return "Unrecognized files"
        case "unsupported": return "Unsupported build"
        case nil: return "Not detected"
        default: return "Check installation"
        }
    }

    private func row(_ text: String, _ icon: String, _ page: Page, caption: String? = nil) -> some View {
        let selected = page == model.page
        return Button {
            model.page = page
        } label: {
            HStack(spacing: 8) {
                Image(systemName: icon).frame(width: 19).foregroundStyle(selected ? Color.accentColor : .secondary)
                VStack(alignment: .leading, spacing: 2) {
                    Text(text).multilineTextAlignment(.leading)
                    if let caption { Text(caption).font(.caption).foregroundStyle(.secondary) }
                }
                Spacer(minLength: 0)
            }.padding(.horizontal, 8).padding(.vertical, 6).frame(maxWidth: .infinity, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: 6).fill(selected ? Color.accentColor.opacity(0.13) : Color.clear))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).disabled(model.busy != nil)
            .accessibilityAddTraits(selected ? [.isSelected] : [])
    }

    @ViewBuilder private func gameView(_ game: Game) -> some View {
        heading(game.title, "Steam build \(game.build_id)  ·  \(game.framework)")
        VStack(alignment: .leading, spacing: 8) {
            Label(stateTitle(game.availability == "research" ? "research" : (model.selectedRoot == nil && model.roots(game).count > 1 ? "Select an installation" : model.state)), systemImage: statusIcon(model.state))
                .font(.headline)
            if model.state == "patched" {
                if model.backup == "verified" {
                    Text("Original backup verified and available to restore.").foregroundStyle(.secondary)
                } else {
                    Text("A verified original backup is unavailable. Steam’s file verification can retrieve a clean copy.").foregroundStyle(.secondary)
                }
            } else if let message = model.statusMessage, ["unsupported", "modified", "interrupted", "unavailable"].contains(model.state), game.availability != "research" {
                Text(message).foregroundStyle(.secondary)
            }
            if let path = model.selectedRoot {
                Text((path as NSString).abbreviatingWithTildeInPath).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
            } else {
                Text(model.roots(game).count > 1 ? "Select the installation you want to inspect." : "Choose the game folder if it’s on another drive.").foregroundStyle(.secondary)
            }
            HStack {
                Button("Choose Folder…") { model.pickRoot(for: game) }
                if model.roots(game).count > 1 {
                    Menu("Installations") {
                        ForEach(model.roots(game), id: \.self) { path in
                            Button(path) { model.changeRoot(path, for: game) }
                        }
                    }
                }
            }.disabled(model.busy != nil)
        }
        Divider()
        if let profiles = game.controllers, !profiles.isEmpty {
            detail("Controllers", profiles.map(\.model).joined(separator: " and "))
        }
        if !game.scope.isEmpty { textList("Changes", game.scope) }
        if !game.limitations.isEmpty { textList("Before you apply", game.limitations) }
        if let root = model.selectedRoot {
            Button("Prepare Compatibility Report…") { model.prepareReport(game, root: root) }
                .disabled(model.busy != nil)
        }
        if let root = model.selectedRoot, game.availability != "research" {
            Divider()
            HStack {
                if model.state == "original" {
                    if model.planned {
                        Button("Apply Patch…") { pending = .apply }.buttonStyle(.borderedProminent)
                    } else {
                        Button("Preview Patch") { model.perform("plan", game: game, root: root) }.buttonStyle(.borderedProminent)
                    }
                } else if model.state == "interrupted" {
                    Button("Recover…") { pending = .recover }.buttonStyle(.borderedProminent)
                } else if model.state == "patched" {
                    Button("Restore Originals…") { pending = .restore }.disabled(model.backup != "verified")
                }
                Button(model.state == "patched" ? "Verify Patch" : "Check Files") { model.perform(model.state == "patched" ? "verify" : "status", game: game, root: root) }
            }.disabled(model.busy != nil)
        }
    }

    private func mappedControl(_ phase: String, _ control: String, _ symbol: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(phase).font(.caption).foregroundStyle(.secondary)
            Label(control.capitalized, systemImage: symbol).font(.title3.weight(.medium))
        }.accessibilityElement(children: .combine)
    }

    @ViewBuilder private var demoView: some View {
        heading("Installation demo", "Synthetic files  ·  No game or controller required")
        Text("Try the same checks used on game files. The toolkit creates a temporary installation, applies a patch and restores the original bytes.")
        Button(model.demo == nil ? "Run Demo" : "Run Again") { model.simulate() }
            .buttonStyle(.borderedProminent).disabled(model.busy != nil)
        if let demo = model.demo {
            Divider()
            if let mapping = demo.mapping {
                HStack(spacing: 20) {
                    mappedControl("Original", mapping.original, "gamecontroller")
                    Image(systemName: "arrow.right").accessibilityHidden(true).foregroundStyle(.secondary)
                    mappedControl("Patched", mapping.patched, "gamecontroller")
                    Spacer()
                    Text(mapping.action).font(.headline)
                }.padding(.vertical, 2)
                Divider()
            }
            ForEach(Array(demo.steps.enumerated()), id: \.offset) { _, step in
                HStack(alignment: .top, spacing: 12) {
                    Image(systemName: "checkmark.circle").foregroundStyle(.secondary).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 3) { Text(step.title).font(.headline); Text(step.detail).foregroundStyle(.secondary) }
                }
            }
        }
    }
}

private func statusIcon(_ state: String) -> String {
    switch state {
    case "original", "patched": return "checkmark.seal"
    case "missing": return "folder"
    default: return "info.circle"
    }
}

func heading(_ title: String, _ subtitle: String) -> some View {
    VStack(alignment: .leading, spacing: 5) {
        Text(title).font(.system(size: 28, weight: .semibold)).accessibilityAddTraits(.isHeader)
        Text(subtitle).foregroundStyle(.secondary).font(.subheadline)
    }
}

private func detail(_ title: String, _ value: String) -> some View {
    VStack(alignment: .leading, spacing: 6) { Text(title).font(.headline); Text(value).textSelection(.enabled) }
}

private func textList(_ title: String, _ entries: [String]) -> some View {
    VStack(alignment: .leading, spacing: 7) {
        Text(title).font(.headline)
        ForEach(Array(entries.enumerated()), id: \.offset) { _, entry in
            HStack(alignment: .firstTextBaseline, spacing: 8) { Text("•").foregroundStyle(.secondary).accessibilityHidden(true); Text(entry).textSelection(.enabled) }
        }
    }
}
