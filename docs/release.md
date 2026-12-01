# Release candidate 0.1.0rc1

The first public candidate integrates verified file transformations for Hacktag and Cuphead, a five-game catalog, a native controller monitor, a shared CLI and recovery-tested installation. Three historical games have documented installation gates. The release adds two Cuphead hardware profiles while keeping every original hardware profile intact. [Build-level evidence](measurements.md) · [Physical acceptance](acceptance.md)

## Artifacts and signature

The release includes a deterministic source ZIP, a universal macOS application ZIP and a SHA-256 file for each download. The app contains the Python engine, registry and native UI. Users install Python dependencies separately from the hash-locked wheel list. The public repository starts from a reviewed export of project-owned code. The original private repository and local patch workspaces retain their histories.

The macOS binary has an ad-hoc signature (`codesign --sign -`). It has no Developer ID Application signature or Apple notarization ticket. The checksum checks file integrity against the release manifest. For a locally built copy, use the verified source and Xcode Command Line Tools. No paid credentials were used. [Apple’s direct distribution guidance](https://developer.apple.com/developer-id/)

## Reproduce

From a clean checkout with Python 3.11+ and the release's build tools, run:

```sh
scripts/build-source build/source
scripts/package-macos build/app
macos/verify
./controller-kit demo --json
```

The source packager reads every path from `release-files.txt`. The app packager compiles both architectures, embeds its engine allowlist, verifies the signature, and writes the ZIP in a stable order with fixed entry timestamps. A different Swift compiler, SDK or compression library can change output bytes. Read the verification report for the tested host and repeatability scope.

## Open acceptance work

Capture both players’ independent movement, the corrected controls, reconnection behavior and restoration on each release build. Confirm which older macOS versions and Intel systems run the required wheels and the actual games. Obtain pristine source files before promoting Cactus or Streets of Rogue. Cult also needs a rebuilt and validated runtime solution for the current game update. [Acceptance checklist](acceptance.md)
