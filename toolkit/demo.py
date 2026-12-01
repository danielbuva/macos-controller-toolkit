"""A real transaction against generated button bindings in a temporary directory."""
import hashlib
import json
import platform
import tempfile
from pathlib import Path
from time import perf_counter_ns

from . import transaction

TARGET = "Controls/bindings.json"


def encoded(pause):
    return (json.dumps({"move": "left stick", "pause": pause}, sort_keys=True) + "\n").encode()


def run():
    original, patched = encoded("right bumper"), encoded("start")
    before = {TARGET: hashlib.sha256(original).hexdigest()}
    after = {TARGET: hashlib.sha256(patched).hexdigest()}
    steps = []
    timings = {}
    with tempfile.TemporaryDirectory(prefix="controller-kit-demo-") as temp:
        root, state = Path(temp) / "game", Path(temp) / "receipt"
        file = root / TARGET
        file.parent.mkdir(parents=True)
        file.write_bytes(original)
        args = (root, state, before, after)

        def build(stage):
            result = json.loads(file.read_bytes())
            result["pause"] = "start"
            target = stage / TARGET
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(result, sort_keys=True) + "\n")

        def step(title, detail):
            steps.append({"title": title, "state": transaction.inspect(*args), "detail": detail})

        step("Recognize the original", "The fixture assigns Pause to the right bumper.")
        start = perf_counter_ns()
        transaction.apply(*args, build)
        timings["apply_ms"] = round((perf_counter_ns() - start) / 1e6, 2)
        step("Install and verify", "The patch moves Pause to Start. Movement still uses the left stick.")
        if file.read_bytes() != patched:
            raise RuntimeError("Demo installation verification failed")
        transaction.apply(*args, build)
        step("Apply again", "The same verified output is already installed.")
        start = perf_counter_ns()
        transaction.restore(*args)
        timings["restore_ms"] = round((perf_counter_ns() - start) / 1e6, 2)
        if file.read_bytes() != original:
            raise RuntimeError("Demo restoration verification failed")
        step("Restore the backup", "The restored file matches the original SHA-256.")
        newer = encoded("game update")
        file.write_bytes(newer)
        try:
            transaction.apply(*args, build)
        except transaction.TransactionError:
            if file.read_bytes() != newer:
                raise RuntimeError("An unexpected file was overwritten")
        else:
            raise RuntimeError("An unexpected file was accepted")
        step("Reject an unknown version", "The fixture now represents a game update. The engine refused it and preserved its bytes.")
    return {"fixture": "synthetic", "state": steps[-1]["state"], "mapping": {"action": "Pause",
            "original": json.loads(original)["pause"], "patched": json.loads(patched)["pause"]}, "message": "Verified apply and restore, then rejected a simulated update.",
            "steps": steps, "measurements": {**timings, "fixture_bytes": len(original), "python": platform.python_version(),
                                             "system": platform.system(), "architecture": platform.machine()}}
