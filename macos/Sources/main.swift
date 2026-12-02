import AppKit
import SwiftUI

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private let workspace = Workspace()
    private var window: NSWindow?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let item = NSMenuItem()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About Controller Toolkit", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Quit Controller Toolkit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = appMenu
        menu.addItem(item)
        let edit = NSMenuItem()
        let editing = NSMenu(title: "Edit")
        editing.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.submenu = editing
        menu.addItem(edit)
        NSApp.mainMenu = menu
        let content = NSHostingController(rootView: WorkspaceView(model: workspace))
        let window = NSWindow(contentViewController: content)
        self.window = window
        window.styleMask = [.titled, .closable, .resizable, .miniaturizable]
        window.title = "Controller Toolkit"
        window.setContentSize(NSSize(width: 860, height: 600))
        window.minSize = NSSize(width: 690, height: 430)
        window.delegate = self
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        Task { await workspace.reload() }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard workspace.busy != nil else { return .terminateNow }
        let alert = NSAlert()
        alert.messageText = "An operation is running"
        alert.informativeText = "Wait for it to finish before quitting Controller Toolkit."
        alert.addButton(withTitle: "Continue")
        alert.runModal()
        return .terminateCancel
    }
    func windowShouldClose(_ sender: NSWindow) -> Bool { applicationShouldTerminate(NSApp) == .terminateNow }
}

@main
enum ControllerApplication {
    @MainActor static func main() {
        if CommandLine.arguments.dropFirst() == ["--check-installation"] {
            do {
                let games = try JSONDecoder().decode([Game].self, from: Engine.run(["list"]))
                let receipt = try JSONDecoder().decode(Demonstration.self, from: Engine.run(["demo"]))
                guard !games.isEmpty, !receipt.steps.isEmpty else { throw EngineFailure("Registry or demonstration returned no entries.") }
                if !Engine.usesOverride, Engine.managedInterpreter != nil {
                    print("Using the managed Python runtime.")
                }
                print("Bundled engine returned \(games.count) game profiles and completed \(receipt.steps.count) synthetic steps.")
            } catch {
                FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
                exit(1)
            }
            return
        }
        let application = NSApplication.shared
        let delegate = AppDelegate()
        application.delegate = delegate
        application.setActivationPolicy(.regular)
        withExtendedLifetime(delegate) { application.run() }
    }
}
