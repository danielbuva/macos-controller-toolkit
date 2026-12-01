"""All front ends enter here. Game adapters may only build into a new staging directory."""
import importlib
import platform
import sys
import tempfile
from pathlib import Path

from . import __version__, discovery, transaction

STATUS = {
    "original": "Original game files match the registered build.",
    "patched": "Every registered output matches the patch.",
    "interrupted": "An installation or restoration was interrupted. Use Recover to clear incomplete preparation or restore the verified original files.",
    "modified": "Game files differ from the registered original and patch. A legacy patch or update may be present.",
    "unsupported": "The required game files or matching Steam build are unavailable.",
}


def preflight(entry, root):
    if entry["availability"] != "available":
        return {"state": "unsupported", "message": "Installation is closed for this recipe. " + " ".join(entry["limitations"])}
    try:
        meta = discovery.manifest(entry, root)
    except (OSError, ValueError) as error:
        return {"state": "unsupported", "message": f"Cannot establish the Steam build. {error}"}
    if meta.get("buildid") != entry["build_id"]:
        return {"state": "unsupported", "message": f"Installed Steam build {meta.get('buildid', 'unknown')}. The verified build is {entry['build_id']}."}
    return None


def args_for(entry, root):
    return (root, discovery.state_directory(root, entry["steam_appid"]), entry["originals"], entry["outputs"])


def status(entry, root):
    blocked = preflight(entry, root)
    if blocked:
        return blocked
    args = args_for(entry, root)
    state = transaction.inspect(*args)
    backup = transaction.backup_status(*args)
    message = STATUS[state]
    legacy = entry.get("legacy_outputs")
    if state == "modified" and legacy and transaction.inspect(*args[:3], legacy) == "patched":
        return {"state": state, "backup": backup, "legacy_patch": True,
                "message": "A known historical patch is installed. Restore its verified original with your prior backup or Steam before applying this toolkit recipe."}
    if state == "patched" and backup != "verified":
        message += " No verified toolkit backup is available for restoration."
    elif backup == "damaged":
        message += " The stored backup failed its integrity check."
    return {"state": state, "message": message, "backup": backup}


def installations(entry, libraries):
    found = []
    for library in libraries:
        root = library / "steamapps/common" / entry["install_dir"]
        if root.is_dir():
            try:
                result = status(entry, root)
            except (RuntimeError, OSError, ValueError) as error:
                result = {"state": "unavailable", "message": str(error)}
            found.append({"root": str(root), **result})
    return found


def stage_files(entry, root, stage):
    try:
        adapter = importlib.import_module(f".adapters.{entry['id']}", __package__)
        adapter.build(root, stage)
    except ImportError as error:
        raise ValueError(f"Missing adapter dependency ({error.name}). Use the project's Python environment and pinned requirements.") from error
    except SystemExit as error:
        raise ValueError(f"Adapter rejected the game files. {error}") from error
    blocked = preflight(entry, root)
    if blocked:
        raise ValueError(blocked["message"])


def command(name, entry, root):
    current = status(entry, root)
    if name in ("status", "verify"):
        return current
    if current["state"] == "unsupported":
        raise ValueError(current["message"])
    args = args_for(entry, root)

    def build(stage):
        stage_files(entry, root, stage)
        if name == "apply":
            discovery.check_idle(root)

    if name == "plan":
        if current["state"] == "original":
            with tempfile.TemporaryDirectory(prefix="controller-kit-plan-") as temp:
                stage = Path(temp)
                build(stage)
                transaction.verify_stage(stage, entry["outputs"])
            message = "Dry run passed. All proposed files match the expected patch hashes."
        elif current["state"] == "patched":
            message = "The complete patch is already present."
        else:
            raise ValueError(current["message"])
        return {**current, "message": message, "scope": entry["scope"], "file_count": len(entry["outputs"])}
    if sys.platform != "darwin":
        raise ValueError("Installing, recovering and restoring a game require macOS")
    discovery.check_idle(root)
    if name == "apply":
        result = transaction.apply(*args, build)
    elif name == "restore":
        result = transaction.restore(*args)
    elif name == "recover":
        result = transaction.recover(*args)
    else:
        raise ValueError(f"Unknown command {name}")
    return {"state": result, "message": STATUS[result]}


def report(entry, root):
    """Return a shareable base report. Never include paths, device serials, logs or account IDs."""
    result = {"toolkit": __version__, "game": entry["title"], "registered_build": entry["build_id"],
              "state": status(entry, root)["state"], "macos": platform.mac_ver()[0], "architecture": platform.machine()}
    try:
        build_id = discovery.manifest(entry, root).get("buildid", "")
        if build_id.isascii() and build_id.isdecimal():
            result["detected_build"] = build_id
    except (OSError, ValueError):
        pass
    # Product names can be user-configured, so export only numeric IDs and transport.
    result["controllers"] = [{k: d[k] for k in ("vendor_id", "product_id", "transport")} for d in discovery.controllers()]
    result["user_observation"] = ""
    return result
