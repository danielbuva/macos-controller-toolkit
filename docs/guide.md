# Using Controller Toolkit

## Install and inspect

1. Download the source archive or the macOS app ZIP and its neighboring SHA-256 file. In the download directory, run `shasum -a 256 -c Controller-Toolkit-0.1.0rc1-macOS.zip.sha256` for the app. The native interface requires macOS 13 or later. The tested host was Apple silicon with macOS 26.6.2. The engine requires Python 3.11 or later. Package availability also depends on your interpreter and architecture. [Release](https://github.com/danielbuva/macos-controller-toolkit/releases/tag/v0.1.0-rc.1)
2. Extract the app and move it to Applications. The native binary is ad-hoc signed and has no Developer ID or notarization ticket. If Gatekeeper prevents opening the download, build the reviewed source locally with `scripts/package-macos` and the Xcode Command Line Tools, or use the CLI directly. [Distribution details](release.md)
3. To build game patches, install the pinned wheels in the application's dedicated environment. Install a 64-bit Python from python.org or Homebrew first. A failed wheel install means this interpreter/platform combination lacks a supported dependency.

```sh
VENV="$HOME/Library/Application Support/Controller Toolkit/venv"
python3 -m venv "$VENV"
"$VENV/bin/python3" -m pip install --require-hashes --only-binary=:all: -r "/Applications/Controller Toolkit.app/Contents/Resources/Engine/requirements-lock.txt"
```

For the source CLI instead, run the following in the extracted source directory. Discovery and the synthetic demo use the Python standard library.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements-lock.txt
./controller-kit list
./controller-kit controllers
```

## Patch a game

1. Wake the two controllers in the documented Bluetooth modes. The monitor identifies devices by vendor ID, product ID and transport. Press each control and check which physical input changes. The game's numbering can differ from this raw HID view.
2. Quit the game and allow Steam updates to finish. If the game receives virtual instead of physical controllers, check **Steam Library → game Properties → Controller** and select the documented per-game override. Hacktag's configuration expects the Pro 3 as player one and the Ultimate 2 as player two.
3. Select the installation in Games. **Preview Patch** builds and checks temporary outputs. Read the listed changes and limitations before selecting **Apply Patch**. Installations on another registered Steam library also appear. **Choose Folder** accepts the game directory containing the app under that library's `steamapps/common`.
4. **Verify Patch** rereads the installation. Launch through Steam as usual. A passing file check proves the expected patch is present. Use the [acceptance sequence](acceptance.md) to check gameplay.

The CLI takes the game ID from `list`. Add `--root "/path/to/steamapps/common/Hacktag"` when more than one copy exists. Append `--json` to any subcommand for machine-readable results.

```sh
./controller-kit plan hacktag
./controller-kit apply hacktag
./controller-kit verify hacktag
./controller-kit restore hacktag
./controller-kit status hacktag
```

After restoration, `status` should read `original`. The `verify` command tests for the **patched** hash set and exits 1 on other recognized states. A command error exits 2. Inspect the message for a permission problem, missing prerequisite or file mismatch.

## Recover or troubleshoot

| Observation | Action |
| --- | --- |
| Interrupted | Quit the game and use **Recover** or `./controller-kit recover GAME`. A write-phase recovery checks all files and completes a return to verified originals. An interrupted preparation can be discarded. |
| Unknown build, modified or missing files | Confirm the selected library and Steam build, then inspect the report. Keep any existing mod backups. Steam's own file verification can replace modified files, so decide whether you want those changes first. |
| Already patched, backup missing | The toolkit recognized a patch that may predate this installation of the utility. Use your verified historical backup or Steam's official file verification to obtain originals. |
| Damaged backup | Preserve the game and backup folders. The toolkit refuses restoration until it has intact, matching originals. A backup for a different Steam build cannot substitute. |
| macOS refuses to launch patched Cuphead | Cuphead’s original bundle signature covers the resource file this patch changes. Restore the verified originals, then check the game in Steam. |
| Permission or disk-space error | Check ownership, available space on the game and home volumes, and that Steam has finished updating. Large games need room for the generated files and original copies. Keep the app under your normal user account. |
| Controller appears with different numbers, both pads move one player, or the controller is absent | Compare transport and product ID, wake/reconnect the device, inspect raw inputs and record the Steam Input setting and player order. USB and wireless dongles can expose different identities. |
| Device appears in macOS but no inputs reach the monitor | Bring the utility to the foreground, reconnect and check macOS privacy prompts for the particular device. Other device types and unrecognized IDs may have no named mapping. |

Use **Prepare Compatibility Report** or run `./controller-kit report GAME --json`. Inspect the result locally and add a brief observation with the physical control, expected action, observed action, scene and player. Submit the report using the compatibility issue form. Keep game files, saves and complete logs private. [Compatibility reports](https://github.com/danielbuva/macos-controller-toolkit/issues/new/choose)

## Uninstall

Restore each game first and check for the original state. Move the app to the Trash, or remove the extracted source folder. Backups and journals live under `~/Library/Application Support/Controller Toolkit/Installs`. Keep them until every restoration you need is verified. The optional Python environment lives alongside them in `venv`.
