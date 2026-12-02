import AppKit
import SwiftUI

enum Page: Hashable { case game(String), devices, demo }

@MainActor
final class Workspace: ObservableObject {
    @Published var games: [Game] = []
    @Published var page: Page? = .demo
    @Published var busy: String?
    @Published var issue: String?
    @Published var result: String?
    @Published var reportText: String?
    @Published var demo: Demonstration?
    @Published var selectedRoot: String?
    @Published var state = "missing"
    @Published var backup: String?
    @Published var statusMessage: String?
    @Published var planned = false
    @Published private(set) var runtimeReady = Engine.managedInterpreter != nil
    private var inspected: [String: Install] = [:]
    private var manualRoots: [String: Set<String>] = [:]

    var game: Game? {
        guard case let .game(id) = page else { return nil }
        return games.first { $0.id == id }
    }

    func select() {
        issue = nil
        result = nil
        planned = false
        backup = nil
        statusMessage = nil
        reportText = nil
        guard let game else { selectedRoot = nil; state = "missing"; return }
        let install = inspected[game.id] ?? (game.installs.count == 1 ? game.installs.first : nil)
        backup = install?.backup
        statusMessage = install?.message
        selectedRoot = install?.root
        state = install?.state ?? "missing"
    }

    func roots(_ game: Game) -> [String] {
        Set(game.installs.map(\.root)).union(manualRoots[game.id] ?? []).sorted()
    }

    func lastInspection(_ game: Game) -> Install? {
        inspected[game.id] ?? game.installs.first
    }

    func changeRoot(_ root: String, for game: Game) {
        guard busy == nil else { return }
        manualRoots[game.id, default: []].insert(root)
        selectedRoot = root
        state = "checking"
        inspected.removeValue(forKey: game.id)
        perform("status", game: game, root: root)
    }

    func reload() async {
        guard busy == nil else { return }
        runtimeReady = Engine.managedInterpreter != nil
        busy = "Checking game files…"
        issue = nil
        defer { busy = nil }
        do {
            let list = try await Engine.decode(["list"], as: [Game].self)
            let initial = games.isEmpty
            games = list.sorted { $0.title < $1.title }
            inspected.removeAll()
            if initial, let first = games.first(where: { $0.id == "hacktag" }) ?? games.first { page = .game(first.id) }
            select()
        } catch { issue = error.localizedDescription }
    }

    func perform(_ command: String, game: Game, root: String) {
        guard busy == nil else { return }
        let labels = ["plan":"Checking patch prerequisites…", "apply":"Building and verifying files…", "verify":"Verifying file contents…", "restore":"Restoring original files…", "recover":"Recovering installation…", "status":"Checking this folder…"]
        busy = labels[command] ?? "Checking…"
        issue = nil
        result = nil
        planned = false
        Task {
            defer { busy = nil }
            do {
                let outcome = try await Engine.decode([command, game.id, "--root", root], as: Outcome.self)
                state = outcome.state
                result = outcome.message
                let updated = ["apply", "recover", "restore"].contains(command) ? try? await Engine.decode(["status", game.id, "--root", root], as: Outcome.self) : nil
                state = updated?.state ?? outcome.state
                backup = updated?.backup ?? outcome.backup
                statusMessage = updated?.message ?? outcome.message
                inspected[game.id] = Install(root: root, state: state, backup: backup, message: statusMessage)
                planned = command == "plan" && state == "original"
            } catch {
                let reason = error.localizedDescription
                // A failure after a partial write must expose the recovered or
                // interrupted state before another operation can be offered.
                let fresh = command == "status" ? nil : try? await Engine.decode(["status", game.id, "--root", root], as: Outcome.self)
                state = fresh?.state ?? "unchecked"
                backup = fresh?.backup
                statusMessage = fresh?.message
                inspected[game.id] = Install(root: root, state: state, backup: backup, message: statusMessage)
                issue = reason
            }
        }
    }

    func simulate() {
        guard busy == nil else { return }
        busy = "Running on a temporary fixture…"
        issue = nil
        demo = nil
        Task {
            defer { busy = nil }
            do { demo = try await Engine.decode(["demo"], as: Demonstration.self) }
            catch { issue = error.localizedDescription }
        }
    }

    func pickRoot(for game: Game) {
        let panel = NSOpenPanel()
        panel.message = "Select the \(game.title) installation folder that contains the .app."
        panel.prompt = "Check Folder"
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url { changeRoot(url.path, for: game) }
    }

    func prepareReport(_ game: Game, root: String) {
        guard busy == nil else { return }
        busy = "Preparing compatibility report…"
        issue = nil
        Task {
            defer { busy = nil }
            do {
                let data = try await Task.detached { try Engine.run(["report", game.id, "--root", root]) }.value
                let object = try JSONSerialization.jsonObject(with: data)
                let pretty = try JSONSerialization.data(withJSONObject: object, options: [.prettyPrinted, .sortedKeys])
                reportText = String(decoding: pretty, as: UTF8.self)
            } catch { issue = error.localizedDescription }
        }
    }

    func installRuntime() {
        guard busy == nil else { return }
        busy = "Installing game patch dependencies…"
        issue = nil
        result = nil
        Task {
            defer { busy = nil }
            do {
                let outcome = try await Engine.decode(["setup-runtime"], as: Outcome.self)
                runtimeReady = Engine.managedInterpreter != nil
                result = outcome.message
            } catch {
                runtimeReady = Engine.managedInterpreter != nil
                issue = error.localizedDescription
            }
        }
    }

    func setup() {
        let file = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/Setup.txt")
        NSWorkspace.shared.open(file)
    }
}
