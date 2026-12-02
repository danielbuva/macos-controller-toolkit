"""Install the bundled lockfile into a dedicated, versioned user environment."""
import fcntl
import hashlib
import os
import subprocess
import sys
from pathlib import Path

LOCKFILE = Path(__file__).resolve().parents[1] / "requirements-lock.txt"
IMPORT_CHECK = "import UnityPy, TypeTreeGeneratorAPI, dnfile"


def install():
    if sys.platform != "darwin":
        raise ValueError("Managed runtime setup is available on macOS.")
    if sys.implementation.name != "cpython" or not (3, 11) <= sys.version_info[:2] <= (3, 14):
        raise ValueError("Use standard CPython 3.11 through 3.14 to set up game patching.")
    digest = hashlib.sha256(LOCKFILE.read_bytes()).hexdigest()
    folder = Path.home() / "Library/Application Support/Controller Toolkit/Runtimes" / digest
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    python = folder / "bin/python3"
    ready = folder / "ready"
    with (folder / ".setup.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Game patching setup is already running.") from exc
        if ready.is_file() and os.access(python, os.X_OK):
            probe = subprocess.run([python, "-I", "-B", "-c", IMPORT_CHECK], capture_output=True, timeout=30)
            if probe.returncode == 0:
                return {"state": "ready", "message": "Game patching is already set up."}
        ready.unlink(missing_ok=True)
        run([sys.executable, "-I", "-m", "venv", str(folder)], "Could not create the patch environment.")
        run([python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "install",
             "--index-url", "https://pypi.org/simple", "--only-binary=:all:", "--require-hashes",
             "--retries", "2", "--timeout", "15", "-r", str(LOCKFILE)],
            "Could not install the pinned patch dependencies.")
        run([python, "-I", "-m", "pip", "--isolated", "check"], "Dependencies do not agree.")
        run([python, "-I", "-B", "-c", IMPORT_CHECK], "The installed patch dependencies could not load.")
        # The app only selects this interpreter after all dependencies have loaded.
        ready.touch(exist_ok=False)
    return {"state": "ready", "message": "Game patching is ready."}


def run(command, message):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=240)
    if result.returncode:
        details = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{message}\n{details[-2000:]}")
