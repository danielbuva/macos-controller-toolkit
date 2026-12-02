# Review the toolkit

## In 30 seconds

When a controller's right bumper pauses Hacktag, a successful Bluetooth connection tells you little about the action the game will receive. Watch a synthetic button press travel through the original and corrected routes. The two qualified Steam builds are Hacktag 14962835 and Cuphead 20241530. Both have automated file-level evidence. The three research entries explain why installation stays disabled for the other games. [Mapping walkthrough](media/hacktag-mapping-walkthrough.mp4) · [Physical acceptance record](acceptance.md)

## In five minutes

From the source checkout, run the following on macOS or Linux with Python 3.11 or newer. The demo builds temporary files and performs an actual install and restore with the toolkit's transaction engine. It then simulates a game update and verifies that the unrecognized bytes survive.

```sh
./controller-kit demo
./controller-kit demo --json
```

Compare the results with the Hacktag case study. Two stored action tables must agree and ten managed input readers must reach Unity's named actions. The measured D-pad uses one-based axes 5 and 6. The Cuphead recipe solves a different problem: new profile IDs allow separate player assignments while the shipped controller profiles stay intact. [Hacktag source and measurements](../toolkit/adapters/hacktag/README.md) · [Cuphead recipe](../toolkit/adapters/cuphead/data.json)

## In 30 minutes

1. Read the Steam build and fingerprint checks. Consider an update that preserves the target path and Unity version. Find where the toolkit stops before touching its files. [Discovery](../toolkit/discovery.py) · [Service and preflight](../toolkit/service.py)
2. Trace one recognized install into the engine. Locate the backup verification, persistent journal, one-file replacement and recovery check for an unknown third value. Read the process-death test to see what survives a hard exit. [Transaction engine](../toolkit/transaction.py) · [Failure tests](../tests/test_transaction.py)
3. Inspect the changed-object and managed-byte boundaries. Then compare those guarantees with the evidence for a physical button press and with the missing two-player gameplay acceptance. [Hacktag managed reader verification](../toolkit/adapters/hacktag/managed.py) · [Historical evidence](audit.md) · [Physical checklist](acceptance.md)
4. Run the suite in an isolated environment from the release checkout. The tests generate their own data. The private-copy timing report describes the runs that additionally exercised genuine game files. [File-level measurements](measurements.md)

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements-lock.txt
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q tests
```
