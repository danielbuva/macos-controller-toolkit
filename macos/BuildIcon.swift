// Original app mark. Render at each icon size to keep small Finder icons crisp.
import AppKit

let directory = URL(fileURLWithPath: CommandLine.arguments[1])
let sizes = [16, 32, 128, 256, 512]
for size in sizes {
    for scale in [1, 2] {
        let pixels = size * scale
        guard let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
                bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                bytesPerRow: pixels * 4, bitsPerPixel: 32),
              let graphics = NSGraphicsContext(bitmapImageRep: bitmap) else { fatalError("Could not create icon bitmap") }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = graphics
        let ctx = graphics.cgContext
        ctx.scaleBy(x: CGFloat(pixels) / 128, y: CGFloat(pixels) / 128)
        let field = NSColor(srgbRed: 0.66, green: 0.25, blue: 0.14, alpha: 1)
        field.setFill()
        NSBezierPath(roundedRect: NSRect(x: 9, y: 9, width: 110, height: 110), xRadius: 25, yRadius: 25).fill()
        // A continuous shell and separated controls remain legible at 16 points.
        let shell = NSBezierPath()
        shell.move(to: NSPoint(x: 22, y: 47))
        shell.curve(to: NSPoint(x: 33, y: 79), controlPoint1: NSPoint(x: 25, y: 60), controlPoint2: NSPoint(x: 26, y: 74))
        shell.curve(to: NSPoint(x: 48, y: 85), controlPoint1: NSPoint(x: 37, y: 83), controlPoint2: NSPoint(x: 43, y: 85))
        shell.line(to: NSPoint(x: 80, y: 85))
        shell.curve(to: NSPoint(x: 95, y: 79), controlPoint1: NSPoint(x: 85, y: 85), controlPoint2: NSPoint(x: 91, y: 83))
        shell.curve(to: NSPoint(x: 106, y: 47), controlPoint1: NSPoint(x: 102, y: 74), controlPoint2: NSPoint(x: 103, y: 60))
        shell.curve(to: NSPoint(x: 90, y: 40), controlPoint1: NSPoint(x: 109, y: 34), controlPoint2: NSPoint(x: 98, y: 30))
        shell.line(to: NSPoint(x: 78, y: 53))
        shell.line(to: NSPoint(x: 50, y: 53))
        shell.line(to: NSPoint(x: 38, y: 40))
        shell.curve(to: NSPoint(x: 22, y: 47), controlPoint1: NSPoint(x: 30, y: 30), controlPoint2: NSPoint(x: 19, y: 34))
        shell.close()
        NSColor(srgbRed: 1, green: 0.95, blue: 0.84, alpha: 1).setFill()
        shell.fill()
        field.setFill()
        NSBezierPath(roundedRect: NSRect(x: 35, y: 65, width: 18, height: 5), xRadius: 1, yRadius: 1).fill()
        NSBezierPath(roundedRect: NSRect(x: 41.5, y: 58.5, width: 5, height: 18), xRadius: 1, yRadius: 1).fill()
        for (x, y) in [(80, 75), (87, 68), (80, 61), (73, 68)] {
            NSBezierPath(ovalIn: NSRect(x: x - 2, y: y - 2, width: 5, height: 5)).fill()
        }
        NSGraphicsContext.restoreGraphicsState()
        let name = "icon_\(size)x\(size)" + (scale == 2 ? "@2x" : "") + ".png"
        try bitmap.representation(using: .png, properties: [:])!.write(to: directory.appendingPathComponent(name))
    }
}
