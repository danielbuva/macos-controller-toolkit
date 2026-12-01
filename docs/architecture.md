# From controller report to game file

The front ends share one compatibility decision and transaction pipeline. A builder knows how a game interprets input. The installer knows how to replace a closed set of local files and recover it after a process exits.

```mermaid
flowchart TD
  UI["macOS app"] --> CLI["Shared CLI and service"]
  Shell["Terminal"] --> CLI
  HID["IOKit HID events"] --> Monitor["Native controller monitor"]
  CLI --> Discover["Steam library, app and build identity"]
  Discover --> Registry["Recipe and exact file hashes"]
  Registry -->|known original| Lock["Acquire writer locks and recheck file state"]
  Lock --> Build["Game-specific builder in staging"]
  Registry -->|already patched or unknown| Status["Report installation state"]
  Build --> Verify["Decode and check permitted changes; verify all output hashes"]
  Verify --> Backup["Retain verified originals"]
  Backup --> Install["Journaled per-file replacement"]
  Install --> Readback["Read back complete installed set"]
  Install --> Recover["Interrupted operation: verify and restore originals"]
```

The engine holds both writer locks through readback.

## Identify the input

`toolkit/discovery.py` reads local Steam library folders and adjacent app manifests. It checks app ID, directory, download state and build ID. The service then compares the complete target set with registered SHA-256 values. The same storefront version can contain a local modification. A matching version label alone cannot authorize a write.

Profiles use Bluetooth transport and numeric hardware IDs. The raw HID monitor reports hardware events. Hacktag explicitly assigns player slots to joystick indexes. Cuphead's Rewired records also have identity matching rules inside the game. The system monitor cannot determine which controller an external process assigns to player two. A human exercises both players to establish that result.

## Build and check boundaries

Each package under `toolkit/adapters` has a registry entry and a narrow build interface. `build(root, stage)` reads a local installation and writes its declared output files into an empty directory. Generated files are decoded again. Only independently registered output digests can be installed.

- Hacktag reconciles two serialized input tables, then resolves the named methods and typed Unity input calls from metadata. It compares every byte outside the ten allowed managed entry spans. [Three-layer case study](../toolkit/adapters/hacktag/README.md)
- Cuphead appends two profiles to Rewired’s controller database. The previous patch repurposed an existing Elecom identity. The current adapter checks the bytes of every pre-existing hardware profile and the semantic contents of the new objects. [Cuphead adapter](../toolkit/adapters/cuphead/)
- The catalog can describe a build without enabling installation. Developers can examine the retained mappings and investigation notes while users see the specific missing evidence. [Historical audit](audit.md) · [Cult update investigation](../toolkit/adapters/cult/README.md)

## Install, refuse or recover

1. Acquire nonblocking advisory locks on the game and state directories. Bind recovery records to the resolved installation path, directory inode and both hash maps.
2. Recognize the whole file set. A matching patch makes Apply idempotent. A mixed set needs a matching journal before recovery is allowed.
3. Journal preparation, generate files privately, validate their exact file list and hashes, and copy originals with metadata. Hash every backup before entering the write phase.
4. Persist the write-phase journal. Write a sibling temporary file, verify its digest, recheck its target and atomically rename it in the target directory. Flush the directory and reread the installed contents. Repeat for each declared path.
5. Verify the complete set before clearing the journal. On a caught failure, attempt recovery. After process termination the next run exposes Recover. During a write-phase recovery the engine validates both the backup and the entire mixed set before restoring originals. An unexpected third-party change stops recovery.

Replacement is atomic for an individual file. A running game could observe a mixed set across multiple renames. Quit the game and finish pending Steam operations first. The locks coordinate toolkit processes. They cannot lock Steam, a mod manager, the entire volume or hardware against power loss. macOS copies file data and relevant ACL, stat and extended-attribute metadata. Restoring game data does not recreate save files or change player preferences.

This release supports one canonical mapping set per enabled build. The previous-state boundary is the verified original. An externally patched game may have recognizable output hashes and no toolkit-owned backup. Inspecting both the file state and backup state makes that distinction visible.

## Adding a game

1. Identify the local distribution and build. Establish provenance of clean source bytes, then record the input hashes, controllers, input framework, intended changes and limitations. Start in the research state.
2. Keep the controller mapping and transformation in a game adapter. Decode proposed outputs and prove that original object identities or unaffected binary regions survived. Add synthetic tests for incorrect identities, unexpected structures and input-number conversions.
3. Generate twice from verified originals in independent temporary directories. Store the expected output hashes. Perform an isolated transaction and restore; verify every source byte against the original digest. Record toolchain versions and the test environment.
4. Add the registry entry, release file allowlist and tests. Update the acceptance matrix and complete the device-specific gameplay checks before claiming physical support. Public fixtures must be independently generated.
