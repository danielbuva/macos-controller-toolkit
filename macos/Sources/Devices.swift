import Foundation
import IOKit.hid
import Combine

struct InputSample: Identifiable, Equatable {
    let id: UInt32
    let page: UInt32
    let usage: UInt32
    let raw: Int
    let minimum: Int
    let maximum: Int

    var name: String {
        if page == 9 { return "Button \(usage)" }
        let names: [UInt32: String] = [0x30: "X", 0x31: "Y", 0x32: "Z", 0x33: "Rx", 0x34: "Ry", 0x35: "Rz", 0x36: "Slider", 0x37: "Dial", 0x38: "Wheel", 0x39: "Hat switch"]
        return names[usage] ?? "Usage \(usage)"
    }

    var normalized: Double {
        let span = Double(maximum) - Double(minimum)
        guard span > 0 else { return 0 }
        return min(1, max(0, (Double(raw) - Double(minimum)) / span))
    }
}

struct Pad: Identifiable {
    let id: UInt64
    let name: String
    let vendor: Int
    let product: Int
    let transport: String
    var samples: [UInt32: InputSample] = [:]

    var profile: String? {
        guard ["bluetooth", "bluetooth low energy"].contains(transport.lowercased()), vendor == 0x2dc8 else { return nil }
        switch product {
        case 0x6009: return "8BitDo Pro 3"
        case 0x6012: return "8BitDo Ultimate 2 Wireless"
        default: return nil
        }
    }

    func label(_ input: InputSample) -> String {
        guard product == 0x6009, profile != nil, input.page == 9 else { return input.name }
        // Physical labels from the ordered Pro 3 HID capture, not game actions.
        let recorded: [UInt32: String] = [1:"East", 2:"South", 3:"Rear right", 4:"North", 5:"West", 6:"Rear left", 7:"L1", 8:"R1", 9:"L2", 10:"R2", 11:"Select", 12:"Start", 14:"L3", 15:"R3", 17:"L4", 18:"R4"]
        return recorded[input.usage].map { "\(input.name) · \($0)" } ?? input.name
    }
}

// All callbacks are scheduled on the main run loop. Publish one snapshot per
// frame interval rather than invalidating the view on every HID packet.
final class Devices: ObservableObject {
    @Published private(set) var pads: [Pad] = []
    @Published private(set) var errorMessage: String?
    private var manager: IOHIDManager?
    private var current: [UInt64: Pad] = [:]
    private var deviceIDs: [ObjectIdentifier: UInt64] = [:]
    private var dirty = false
    private var timer: Timer?

    static func id(_ device: IOHIDDevice) -> UInt64? {
        var entry: UInt64 = 0
        guard IORegistryEntryGetRegistryEntryID(IOHIDDeviceGetService(device), &entry) == KERN_SUCCESS else { return nil }
        return entry
    }

    func start() {
        guard manager == nil else { return }
        let hid = IOHIDManagerCreate(kCFAllocatorDefault, 0)
        manager = hid
        let matches = [4, 5].map { [kIOHIDDeviceUsagePageKey: 1, kIOHIDDeviceUsageKey: $0] }
        IOHIDManagerSetDeviceMatchingMultiple(hid, matches as CFArray)
        let context = Unmanaged.passUnretained(self).toOpaque()
        IOHIDManagerRegisterDeviceMatchingCallback(hid, { context, result, _, device in
            guard let context, result == kIOReturnSuccess else { return }
            Unmanaged<Devices>.fromOpaque(context).takeUnretainedValue().add(device)
        }, context)
        IOHIDManagerRegisterDeviceRemovalCallback(hid, { context, _, _, device in
            guard let context else { return }
            Unmanaged<Devices>.fromOpaque(context).takeUnretainedValue().remove(device)
        }, context)
        IOHIDManagerRegisterInputValueCallback(hid, { context, result, _, value in
            guard let context, result == kIOReturnSuccess else { return }
            Unmanaged<Devices>.fromOpaque(context).takeUnretainedValue().sample(value)
        }, context)
        IOHIDManagerScheduleWithRunLoop(hid, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)
        let status = IOHIDManagerOpen(hid, 0)
        if status != kIOReturnSuccess {
            stop()
            errorMessage = "macOS could not open the controller input stream (\(status)). Reconnect the controller and retry."
            return
        }
        errorMessage = nil
        timer = Timer.scheduledTimer(withTimeInterval: 1 / 24.0, repeats: true) { [weak self] _ in
            guard let self, self.dirty else { return }
            self.pads = self.current.values.sorted { ($0.name, $0.id) < ($1.name, $1.id) }
            self.dirty = false
        }
    }

    func stop() {
        guard let hid = manager else { return }
        timer?.invalidate()
        timer = nil
        IOHIDManagerUnscheduleFromRunLoop(hid, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)
        IOHIDManagerClose(hid, 0)
        manager = nil
        deviceIDs.removeAll()
        current.removeAll()
        pads.removeAll()
        dirty = false
    }

    private func add(_ device: IOHIDDevice) {
        guard let id = Self.id(device) else { return }
        func property(_ key: String) -> Any? { IOHIDDeviceGetProperty(device, key as CFString) }
        guard (property("GCSyntheticDevice") as? NSNumber)?.boolValue != true else { return }
        deviceIDs[ObjectIdentifier(device)] = id
        current[id] = Pad(id: id, name: property(kIOHIDProductKey) as? String ?? "Game controller",
                          vendor: (property(kIOHIDVendorIDKey) as? NSNumber)?.intValue ?? 0,
                          product: (property(kIOHIDProductIDKey) as? NSNumber)?.intValue ?? 0,
                          transport: property(kIOHIDTransportKey) as? String ?? "Unknown transport")
        dirty = true
    }

    private func remove(_ device: IOHIDDevice) {
        // The IORegistry service can already be gone when IOKit reports removal.
        guard let id = deviceIDs.removeValue(forKey: ObjectIdentifier(device)) else { return }
        current.removeValue(forKey: id)
        dirty = true
    }

    private func sample(_ value: IOHIDValue) {
        let element = IOHIDValueGetElement(value)
        let page = IOHIDElementGetUsagePage(element)
        let usage = IOHIDElementGetUsage(element)
        guard page == 9 || (page == 1 && (0x30...0x39).contains(usage)),
              IOHIDValueGetLength(value) <= MemoryLayout<Int>.size,
              let id = deviceIDs[ObjectIdentifier(IOHIDElementGetDevice(element))], current[id] != nil else { return }
        let key = IOHIDElementGetCookie(element)
        let sample = InputSample(id: key, page: page, usage: usage, raw: IOHIDValueGetIntegerValue(value),
                                 minimum: IOHIDElementGetLogicalMin(element), maximum: IOHIDElementGetLogicalMax(element))
        guard current[id]?.samples[key] != sample else { return }
        current[id]?.samples[key] = sample
        dirty = true
    }
}
