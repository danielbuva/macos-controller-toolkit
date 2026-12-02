# Controller Fixes for macOS

A lot of Mac games connect to modern controllers and then read the buttons as a different layout, and the only fix is usually waiting for the developer. Controller Toolkit patches specific games so the buttons do what they should, keeps the original files, and can undo every change.

In Hacktag, for example, the right bumper on an 8BitDo Pro 3 opened the pause menu. Fixing Unity’s input table wasn’t enough, because the game keeps a second copy of the table and has its own code for reading buttons. The toolkit fixes all three, and adds dedicated controller profiles to Cuphead.

**[Download the macOS release candidate](https://github.com/danielbuva/macos-controller-toolkit/releases/tag/v0.1.0-rc.2) · [Try the interactive walkthrough](https://danielvaldecantos.com/controller-toolkit.html) · [Watch the 19-second synthetic demonstration](docs/media/hacktag-mapping-walkthrough.mp4)**

![Controller Toolkit running a synthetic installation in the native macOS application](macos/installation-demo.png)

## What can I use?

| macOS Steam game | Build | Available in this release |
| --- | --- | --- |
| Hacktag | 14962835 | Install, verify and restore. Three generated files match the historical final patch. |
| Cuphead 1.3.4 | 20241530 | Install, verify and restore. Two additional Rewired hardware profiles preserve existing controllers' records. |
| Assault Android Cactus · Streets of Rogue | 3789944 · 19266903 | Research entries. Retained backups already contain earlier patches. |
| Cult of the Lamb | 25223484 inspected | Research entry. A Steam update left an older launcher component alongside the new executable. |

The profiles target **8BitDo Pro 3** and **8BitDo Ultimate 2 Wireless** over Bluetooth. The release verifies files automatically for two game builds, but **no gameplay configuration has passed acceptance for it yet**. A historical Pro 3 capture records physical input values, and earlier gameplay observations are documented separately. [Physical acceptance record](docs/acceptance.md)

## Start here

- **Install on a Mac.** Open the native application, select a game, and choose **Preview Patch**. It identifies the Steam build, rebuilds the patch in temporary storage and verifies its expected contents. **Apply Patch** creates a checked backup before replacing files. The release requires Python for the engine and uses a local, ad-hoc application signature. [Installation and troubleshooting](docs/guide.md)
- **Try it without a game.** The browser walkthrough follows the bumper and Start button through Hacktag’s three input layers. From the source archive, run `./controller-kit demo` with Python 3.11+ on macOS or Linux to exercise the actual installation engine on generated files. [Browser walkthrough](https://danielvaldecantos.com/controller-toolkit.html)
- **Review the engineering.** Start with the difference between a profile match and a button reader. Then follow how the installer handles losing a process halfway through a replacement. [Hacktag case study](toolkit/adapters/hacktag/README.md) · [Architecture and recovery](docs/architecture.md) · [Timed verification runs](docs/measurements.md)

The application operates on the user's local Steam copy. It keeps per-installation backups outside the game directory. Each adapter declares the precise files and digests it may produce. A changed build or unexpected output disables installation. [Compatibility and contribution guide](docs/architecture.md#adding-a-game) · [Source and historical attribution](THIRD_PARTY_NOTICES.md)

## Reproduce the checks

From the source archive, create and activate a Python 3.11+ virtual environment, then run the following. The macOS application can also be built locally using Xcode Command Line Tools. [Review in 30 seconds, five minutes or 30 minutes](docs/review.md)

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements-lock.txt
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
./controller-kit demo
```
