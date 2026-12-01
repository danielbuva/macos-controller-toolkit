import AppKit
import SwiftUI

/// Synthetic model tests. Optional render arguments use fresh list/demo output
/// from the real CLI. Only the demo page appears in the exported screenshot.
@main
enum Verify {
    @MainActor static func main() throws {
        let axis = InputSample(id: 1, page: 1, usage: 0x30, raw: 0, minimum: -128, maximum: 128)
        precondition(axis.normalized == 0.5 && axis.name == "X")
        let button = InputSample(id: 2, page: 9, usage: 8, raw: 1, minimum: 0, maximum: 1)
        let pro = Pad(id: 1, name: "Other name", vendor: 0x2dc8, product: 0x6009, transport: "Bluetooth Low Energy")
        precondition(pro.profile == "8BitDo Pro 3" && pro.label(button) == "Button 8 · R1")
        let usb = Pad(id: 2, name: "8BitDo Pro 3", vendor: 0x2dc8, product: 0x6009, transport: "USB")
        precondition(usb.profile == nil && usb.label(button) == "Button 8")
        let unknown = Pad(id: 3, name: "8BitDo Pro 3", vendor: 0x2dc8, product: 0x6011, transport: "Bluetooth")
        precondition(unknown.profile == nil)
        let ultimate = Pad(id: 4, name: "", vendor: 0x2dc8, product: 0x6012, transport: "Bluetooth")
        precondition(ultimate.profile == "8BitDo Ultimate 2 Wireless" && ultimate.label(button) == "Button 8")
        print("Physical profile matching, raw labels and axis normalization passed with synthetic inputs.")
        let args = CommandLine.arguments
        guard args.count > 1 else { return }
        guard args.count == 4 else { throw EngineFailure("Pass list.json demo.json screenshot.png") }
        let _ = NSApplication.shared
        NSApp.setActivationPolicy(.accessory)
        NSApp.appearance = NSAppearance(named: .aqua)
        let model = Workspace()
        model.games = try JSONDecoder().decode([Game].self, from: Data(contentsOf: URL(fileURLWithPath: args[1]))).sorted { $0.title < $1.title }
        model.demo = try JSONDecoder().decode(Demonstration.self, from: Data(contentsOf: URL(fileURLWithPath: args[2])))
        guard !model.games.isEmpty, model.demo?.steps.count ?? 0 > 0 else { throw EngineFailure("No real registry or demo results to render.") }
        model.page = .demo
        let window = NSWindow(contentViewController: NSHostingController(rootView: WorkspaceView(model: model)))
        window.styleMask = [.titled, .resizable, .closable, .miniaturizable]
        window.title = "Controller Toolkit"
        window.setContentSize(NSSize(width: 890, height: 640))
        window.setFrameOrigin(NSPoint(x: -10_000, y: -10_000))
        window.orderBack(nil)
        window.display()
        RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.3))
        guard let view = window.contentView,
              let bitmap = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { throw EngineFailure("Could not create preview bitmap") }
        view.cacheDisplay(in: view.bounds, to: bitmap)
        guard let png = bitmap.representation(using: .png, properties: [:]) else { throw EngineFailure("Could not encode screenshot") }
        try png.write(to: URL(fileURLWithPath: args[3]))
        print("Rendered the native demo view with CLI results.")
    }
}
