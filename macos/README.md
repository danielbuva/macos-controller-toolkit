# Controller Toolkit for macOS

The app uses the same Python registry, compatibility checks, builders, receipts and recovery code as the command line. Each game has its own patch scope and acceptance record. Use **Installation demo** for a complete run against generated files.

![Controller Toolkit showing a synthetic Pause binding moving from the right bumper to Start, a verified restore, and a refused update](installation-demo.png)

## Use the app

1. Expand the release ZIP and move **Controller Toolkit.app** to Applications.
2. Install standard CPython 3.11–3.14. Choose **Set Up Patching** to download and verify the app’s pinned dependencies. [Setup instructions](Setup.txt)
3. Select a game. The app searches configured Steam libraries. For another location, use **Choose Folder** and select the directory that contains the game’s app bundle.
4. Review the proposed changes and supported build. Quit the game and finish any Steam update. **Preview Patch** builds in staging and checks the output hashes. A successful preview enables **Apply Patch** and a confirmation prompt.
5. Use **Verify Patch** to reread installed files. **Restore Originals** requires a verified toolkit backup. If an operation was interrupted, choose **Recover**. If restored files or the build are unrecognized, **Prepare Compatibility Report** produces a local preview you can copy into an issue.

The monitor follows live joystick and gamepad events through IOKit. It shows the product and vendor IDs, transport, pressed/released buttons and axis values. For the Bluetooth Pro 3, it labels raw buttons from the recorded physical test sequence. Switching away releases the input stream. The operating system's synthetic Game Controller endpoints are excluded. [Apple’s HID backward compatibility notes](https://developer.apple.com/documentation/gamecontroller/understanding-game-controller-backward-compatibility)

## Build and verify

From the repository root on macOS with Xcode command-line tools and Python 3.11–3.14:

```sh
macos/verify
scripts/package-macos
cd build/distribution
shasum -a 256 -c *.sha256
unzip -q Controller-Toolkit-*-macOS.zip
codesign --verify --deep --strict "Controller Toolkit.app"
"Controller Toolkit.app/Contents/MacOS/ControllerToolkit" --check-installation
```

The check uses the embedded engine to read the registry and complete the synthetic transaction. For a particular Python environment, set `CONTROLLER_KIT_PYTHON` to the absolute interpreter path. Finder launches discover the environment matching the bundled dependency lockfile, then check the legacy manual environment and standard Python locations. [Setup instructions](Setup.txt)

Both architecture slices target macOS 13. SwiftUI and AppKit supply the interface. The build script compiles each architecture, builds the app icon, copies the Python source and pinned dependency list, and signs the resulting universal bundle ad hoc. The ZIP includes the app, and the adjacent SHA-256 covers the ZIP. The installed Python runtime and its dependencies are external.

The release candidate has an ad-hoc signature. It has no Developer ID certificate or Apple notarization ticket. Gatekeeper can restrict downloaded apps, so you may prefer to build the app locally from reviewed source. [Apple’s distribution guidance](https://developer.apple.com/macos/distribution/)

The screenshot can be reproduced in a logged-in macOS session with `macos/verify /tmp/installation-demo.png`. It renders the native view using local CLI discovery and a completed synthetic transaction. The view test also checks profile identity, transport and axis normalization with generated inputs. Physical presses, hot-plugging, sleep/wake and gameplay remain part of manual acceptance.
