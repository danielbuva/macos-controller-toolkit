# File-level verification on two Steam builds

The four private-copy round trips below completed on December 1, 2026. After each installation the shipping CLI's verifier returned `patched`. After each restoration an independent SHA-256 read matched every registered original. These runs exercised the game files, adapters and transaction engine. No game process or controller participated.

| Game and Steam build | Run | Dry run | Build and install | Verify | Restore |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hacktag 14962835 | 1 | 5.804 s | 5.759 s | 0.111 s | 0.265 s |
| Hacktag 14962835 | 2 | 5.232 s | 5.302 s | 0.090 s | 0.229 s |
| Cuphead 20241530 | 1 | 0.969 s | 0.972 s | 0.085 s | 0.201 s |
| Cuphead 20241530 | 2 | 0.852 s | 0.985 s | 0.081 s | 0.199 s |

**What changed.** Hacktag's three-file set has one edited Unity InputManager, one edited JSON TextAsset and ten input-reader prologues. Cuphead's one-file set has two new controller profiles, two registrations in the existing controller database and a change to joystick assignment/backend settings. The full SHA-256 values and scope live with the [Hacktag recipe](../toolkit/adapters/hacktag/data.json) and [Cuphead recipe](../toolkit/adapters/cuphead/data.json).

**Method.** The host was an Apple M2 Pro running macOS 26.6.2 (25G83), arm64 Python 3.14.8 and UnityPy 1.25.2. Each run began with fresh copies of the registered original target files, the local Steam app manifest, and Cuphead's type-reading prerequisites where applicable. Game and backup writes went to a new private temporary directory on the internal APFS volume. Each CLI command ran in a fresh Python process with a temporary home directory. No previous toolkit backup, staged output or journal carried between runs.

The harness used a monotonic timer around each CLI process, including interpreter startup. The dry run performed a separate build. Installation rebuilt from originals, verified the staged set, saved backups and committed file replacements. Independent content checks and fixture copying ran outside the timer. The filesystem cache remained active. Two observations on one machine cannot predict another disk or Mac's performance.

## Reproduce with your own original game files

From the repository root, use the project's Python environment and pass the Steam game directory containing the app bundle. The harness copies the inputs it needs and removes its private copies after both runs.

```sh
.venv/bin/python -m scripts.measure_transactions hacktag "/path/to/steamapps/common/Hacktag"
.venv/bin/python -m scripts.measure_transactions cuphead "/path/to/steamapps/common/Cuphead"
```

For an independently retained original snapshot, supply its directory and `--manifest "/path/to/steamapps/appmanifest_….acf"`. The CLI checks the manifest identity and build as well as the registered content hashes.

## Failure recovery

The transaction tests include an actual child process terminating after committing one file and partially writing another file's temporary sibling. A subsequent invocation identified the open journal, restored the registered originals and removed the partial file. A separate test introduced an external file change after an interruption. Recovery refused to overwrite it and kept the journal. Missing and corrupt backups, concurrent writers, symlinks and an interrupted restore have separate test cases.

```sh
.venv/bin/python -m unittest discover -s tests -p test_transaction.py -v
```

These are generated-file failure tests. Physical power loss and a filesystem that ignores synchronization requests have not been exercised. A separate generated-file run placed the game fixture on an external Journaled HFS+ volume and the backup on internal APFS. Apply, backup verification and restore succeeded, including the original permission bits. Per-file replacement is atomic. Readers can observe mixed versions between replacements, which is why the toolkit requires the game to be closed.

Physical-device controls and gameplay have their own [acceptance record](acceptance.md).
