import SwiftUI

struct DeviceView: View {
    @ObservedObject var devices: Devices
    @State private var selected: UInt64?
    private var pad: Pad? { devices.pads.first { $0.id == selected } ?? devices.pads.first }

    var body: some View {
        VStack(alignment: .leading, spacing: 19) {
            heading("Controller monitor", "Live macOS button and axis readings")
            if let error = devices.errorMessage {
                Label(error, systemImage: "exclamationmark.triangle")
                Button("Try Again") { devices.start() }
            } else if let pad {
                if devices.pads.count > 1 {
                    Picker("Controller", selection: Binding(get: { pad.id }, set: { selected = $0 })) {
                        ForEach(Array(devices.pads.enumerated()), id: \.element.id) { i, device in
                            Text("\(i + 1). \(device.name)").tag(device.id)
                        }
                    }
                }
                VStack(alignment: .leading, spacing: 5) {
                    Label(pad.profile ?? pad.name, systemImage: "gamecontroller").font(.title3.weight(.medium))
                    Text(String(format: "%04X:%04X", pad.vendor, pad.product) + "  ·  " + pad.transport)
                        .font(.system(.subheadline, design: .monospaced)).foregroundStyle(.secondary)
                    if pad.profile == nil { Text("No matching Bluetooth profile in this release. You can still inspect this device.").font(.callout) }
                }
                Divider()
                let controls = pad.samples.values.sorted { ($0.page, $0.usage, $0.id) < ($1.page, $1.usage, $1.id) }
                if controls.isEmpty {
                    Text("Press a button or move a stick. Each control appears when macOS reports a change.")
                } else {
                    ForEach(controls) { input in
                        HStack {
                            Text(pad.label(input)).frame(minWidth: 115, alignment: .leading)
                            if input.page == 9 {
                                Image(systemName: input.raw != 0 ? "circle.inset.filled" : "circle").foregroundStyle(input.raw != 0 ? Color.accentColor : .secondary)
                                Text(input.raw != 0 ? "Pressed" : "Released").foregroundStyle(.secondary)
                            } else {
                                ProgressView(value: input.normalized).frame(maxWidth: 155)
                                Text("\(input.raw)").monospacedDigit()
                            }
                            Spacer()
                        }.font(.callout).accessibilityElement(children: .combine)
                    }
                }
            } else {
                Divider()
                Label("Waiting for a controller", systemImage: "gamecontroller").font(.headline)
                Text("Wake a paired controller or connect one by USB. Select its Bluetooth mode to check for a supported profile.")
            }
        }
    }
}
