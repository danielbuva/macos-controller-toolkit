"""Command-line entry point for the graphical application and shell users."""
import argparse
import contextlib
import json
import subprocess
import sys
from pathlib import Path

from . import __version__


def arguments(argv):
    parser = argparse.ArgumentParser(prog="controller-kit", description="Inspect, install and restore verified macOS controller patches.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("list", "Discover local Steam games and compatibility status"),
        ("controllers", "Show connected joystick and gamepad identities"),
        ("setup-runtime", "Install hash-locked patch dependencies for the macOS app"),
        ("demo", "Run a synthetic installation, restoration and refusal"),
        ("status", "Identify an installation by Steam metadata and file hashes"),
        ("plan", "Build and verify the proposed patch in a temporary directory"),
        ("apply", "Install a recognized patch with a verified backup"),
        ("verify", "Check every registered output against its expected hash"),
        ("restore", "Restore the verified original files"),
        ("recover", "Roll back an interrupted operation"),
        ("report", "Generate compatibility report data for review and sharing"),
    ):
        cmd = sub.add_parser(name, help=description, description=description)
        cmd.add_argument("--json", action="store_true", help="machine-readable output")
        if name not in {"list", "controllers", "demo", "setup-runtime"}:
            cmd.add_argument("game", help="adapter ID shown by list")
            cmd.add_argument("--root", type=Path, help="Steam game directory containing the app bundle")
    return parser.parse_args(argv)


def run(options):
    from . import demo, discovery, registry, service

    name = options.command
    if name == "setup-runtime":
        from .runtime import install

        return install()
    if name == "demo":
        return demo.run()
    if name == "controllers":
        return discovery.controllers()
    catalog = registry.catalog()
    if name == "list":
        libs = discovery.libraries(discovery.STEAM)
        return [{**{k: v for k, v in e.items() if k not in ("originals", "outputs")},
                 "installs": service.installations(e, libs)} for e in catalog.values()]
    if options.game not in catalog:
        raise ValueError("Unknown game ID. Use controller-kit list to see the registry.")
    entry = catalog[options.game]
    root = options.root
    if root is None:
        roots = [lib / "steamapps/common" / entry["install_dir"] for lib in discovery.libraries(discovery.STEAM)]
        roots = [p for p in roots if p.is_dir()]
        if len(roots) != 1:
            raise ValueError("Select one installed Steam game folder with --root.")
        root = roots[0]
    root = root.expanduser().absolute()
    if name == "report":
        return service.report(entry, root)
    return service.command(name, entry, root)


def human(options, value):
    name = options.command
    if isinstance(value, dict) and "error" in value:
        return value["message"]
    if name == "list":
        return "\n\n".join(f"{e['title']}   ({e['id']})\n  {e['availability']} · {e['version']} · build {e['build_id']}\n  "
                           + ("\n  ".join(f"{p['state']} · {p['root']}" for p in e["installs"]) or "No installation found")
                           for e in value)
    if name == "controllers":
        return "\n".join(f"{d['model']} · {d['vendor_id']}:{d['product_id']} · {d['transport']} · "
                         + ("profile found" if d["recognized"] else "unknown profile") for d in value) or "No game controllers detected."
    if name == "demo":
        return "Synthetic installation · temporary files\n" + "\n".join(f"{s['title']} — {s['detail']}" for s in value["steps"])
    if name == "report":
        return json.dumps(value, indent=2)
    return value["message"] + "".join(f"\n  • {s}" for s in value.get("scope", []))


def main(argv=None):
    opts = arguments(argv)
    try:
        # Keep unsolicited library diagnostics out of the JSON protocol.
        if sys.version_info < (3, 11):
            raise ValueError("Controller Toolkit requires Python 3.11 or newer. Install a supported Python and retry.")
        with contextlib.redirect_stdout(sys.stderr):
            value = run(opts)
        code = 1 if opts.command == "verify" and value["state"] != "patched" else 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        value = {"state": "error", "error": type(error).__name__, "message": str(error)}
        code = 2
    print(json.dumps(value, ensure_ascii=False) if opts.json else human(opts, value))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
