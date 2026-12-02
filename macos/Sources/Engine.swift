import CryptoKit
import Foundation

struct Install: Decodable, Hashable {
    let root: String
    let state: String
    let backup: String?
    let message: String?
}

struct Profile: Decodable {
    let model: String
}

struct Game: Decodable, Identifiable {
    let id: String
    let title: String
    let version: String
    let build_id: String
    let framework: String
    let scope: [String]
    let limitations: [String]
    let installs: [Install]
    let availability: String?
    let controllers: [Profile]?
}

struct Outcome: Decodable {
    let backup: String?
    let state: String
    let message: String
}

struct Demonstration: Decodable {
    struct Mapping: Decodable {
        let action: String
        let original: String
        let patched: String
    }
    let mapping: Mapping?

    struct Step: Decodable {
        let title: String
        let state: String
        let detail: String
    }
    let message: String
    let steps: [Step]
}

struct EngineFailure: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

enum Engine {
    private static var supportDirectory: URL {
        // Match Python's Path.home() so the launcher and setup use the same directory.
        let home = ProcessInfo.processInfo.environment["HOME"] ?? NSHomeDirectory()
        return URL(fileURLWithPath: home).appendingPathComponent("Library/Application Support/Controller Toolkit")
    }

    private static var environmentPath: String {
        supportDirectory.appendingPathComponent("venv/bin/python3").path
    }

    static var directory: URL {
        Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/Engine", isDirectory: true)
    }

    static var managedInterpreter: String? {
        let lock = directory.appendingPathComponent("requirements-lock.txt")
        guard let data = try? Data(contentsOf: lock) else { return nil }
        let hash = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        let path = supportDirectory.appendingPathComponent("Runtimes").appendingPathComponent(hash)
        guard FileManager.default.fileExists(atPath: path.appendingPathComponent("ready").path) else { return nil }
        let python = path.appendingPathComponent("bin/python3").path
        return FileManager.default.isExecutableFile(atPath: python) ? python : nil
    }

    static var usesOverride: Bool {
        ProcessInfo.processInfo.environment["CONTROLLER_KIT_PYTHON"] != nil
    }

    static func interpreter(settingUp: Bool = false) throws -> String {
        if let specified = ProcessInfo.processInfo.environment["CONTROLLER_KIT_PYTHON"] {
            guard specified.hasPrefix("/"), FileManager.default.isExecutableFile(atPath: specified) else {
                throw EngineFailure("CONTROLLER_KIT_PYTHON must name an executable Python interpreter by its full path.")
            }
            return specified
        }
        if !settingUp, let managed = managedInterpreter { return managed }
        let basePythons = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3"]
            + (11...14).reversed().map { "/Library/Frameworks/Python.framework/Versions/3.\($0)/bin/python3" }
        let candidates = settingUp ? basePythons + [environmentPath] : [environmentPath] + basePythons
        guard let path = candidates.first(where: FileManager.default.isExecutableFile(atPath:)) else {
            throw EngineFailure("Install Python and set up the toolkit environment. Open Setup Instructions below.")
        }
        return path
    }

    static func decode<T: Decodable>(_ args: [String], as type: T.Type) async throws -> T {
        let data = try await Task.detached(priority: .userInitiated) { try run(args) }.value
        do { return try JSONDecoder().decode(type, from: data) }
        catch { throw EngineFailure("The engine returned an unreadable result. Rebuild the app and engine from the same release. \(error.localizedDescription)") }
    }

    // stdout stays machine-readable. A private temporary file avoids a deadlock if
    // a dependency emits enough diagnostics to fill a second pipe.
    static func run(_ args: [String]) throws -> Data {
        let process = Process()
        let pipe = Pipe()
        let temp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: temp, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        defer { try? FileManager.default.removeItem(at: temp) }
        let stderr = temp.appendingPathComponent("stderr")
        guard FileManager.default.createFile(atPath: stderr.path, contents: nil),
              let errors = FileHandle(forWritingAtPath: stderr.path) else { throw EngineFailure("Could not prepare the engine log in the temporary directory.") }
        defer { try? errors.close() }
        process.currentDirectoryURL = directory
        process.executableURL = URL(fileURLWithPath: try interpreter(settingUp: args.first == "setup-runtime"))
        process.arguments = ["-E", "-s", "-B", "-m", "toolkit.cli"] + args + ["--json"]
        process.standardOutput = pipe
        process.standardError = errors
        process.standardInput = FileHandle.nullDevice
        try process.run()
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()
        if process.terminationStatus != 0 {
            let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
            let diagnostic = (try? String(contentsOf: stderr, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines)
            let message = object?["message"] as? String ?? object?["error"] as? String ?? diagnostic
            throw EngineFailure((message?.isEmpty == false ? message : nil) ?? "The engine exited with status \(process.terminationStatus).")
        }
        return data
    }
}

func stateTitle(_ state: String) -> String {
    switch state {
    case "original": return "Original files verified"
    case "patched": return "Patched files verified"
    case "interrupted": return "Recovery required"
    case "modified": return "Unrecognized file contents"
    case "unsupported": return "Unsupported installation"
    case "research": return "Research profile"
    case "missing": return "No installation found"
    default: return state.replacingOccurrences(of: "_", with: " ").capitalized
    }
}
