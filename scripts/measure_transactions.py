"""Time the shipping CLI on private, disposable copies of two registered games.

Run from the toolkit root with python -m scripts.measure_transactions --help.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from toolkit.registry import catalog


def snapshot(game, source, root):
    paths = {Path(p) for p in game["originals"]}
    if game["id"] == "cuphead":
        data = Path("Cuphead.app/Contents/Resources/Data")
        paths.add(data / "globalgamemanagers.assets")
        paths.update(p.relative_to(source) for p in (source / data / "Managed").glob("*.dll"))
    for relative in sorted(paths):
        path = source / relative
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or indirect input in source snapshot: {relative}")
        output = root / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, output)


def require_hashes(root, expected):
    for relative, digest in expected.items():
        with (root / relative).open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected content for {relative}")


def cycle(game, source, manifest):
    with tempfile.TemporaryDirectory(prefix="controller-measure-") as private:
        scratch = Path(private).resolve()
        if scratch.is_relative_to(source):
            raise ValueError("Use a temporary directory outside the source snapshot")
        root = scratch / "steamapps/common" / game["install_dir"]
        snapshot(game, source, root)
        require_hashes(root, game["originals"])
        manifest_name = f"appmanifest_{game['steam_appid']}.acf"
        shutil.copyfile(manifest, scratch / "steamapps" / manifest_name)
        home = scratch / "home"
        home.mkdir(mode=0o700)
        env = {**os.environ, "HOME": str(home)}
        timings = {}
        for command, expected in (
            ("plan", "original"), ("apply", "patched"), ("verify", "patched"), ("restore", "original")
        ):
            start = time.perf_counter()
            result = subprocess.run(
                [sys.executable, "-m", "toolkit.cli", command, game["id"], "--json", "--root", str(root)],
                env=env, text=True, capture_output=True, check=False,
            )
            timings[command] = round(time.perf_counter() - start, 3)
            if result.returncode:
                raise RuntimeError(f"{command} failed: {result.stdout.strip()} {result.stderr.strip()}")
            if json.loads(result.stdout)["state"] != expected:
                raise ValueError(f"Unexpected installation state after {command}")
            require_hashes(root, game["outputs"] if expected == "patched" else game["originals"])
        return timings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", choices=("hacktag", "cuphead"))
    parser.add_argument("source", type=Path, help="local original game folder containing the .app")
    parser.add_argument("--manifest", type=Path, help="local Steam appmanifest for an offline source snapshot")
    args = parser.parse_args()
    game = catalog()[args.game]
    source = args.source.resolve(strict=True)
    manifest = args.manifest or source.parent.parent / f"appmanifest_{game['steam_appid']}.acf"
    if game["availability"] != "available" or not manifest.is_file():
        parser.error("The recipe must be available and a matching local Steam manifest is required")
    samples = [cycle(game, source, manifest) for _ in range(2)]
    print(json.dumps({"game": game["title"], "build": game["build_id"], "macos": platform.mac_ver()[0],
                      "arch": platform.machine(), "python": platform.python_version(),
                      "seconds": samples}, indent=2))


if __name__ == "__main__":
    main()
