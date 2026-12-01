"""Release registry. Adapter discovery is limited to packages shipped with this build."""
import json
import re
from pathlib import Path, PurePosixPath

ADAPTERS = Path(__file__).parent / "adapters"
PROFILES = [
    {"model": "8BitDo Pro 3", "vendor_id": "2DC8", "product_id": "6009", "transport": "Bluetooth"},
    {"model": "8BitDo Ultimate 2 Wireless", "vendor_id": "2DC8", "product_id": "6012", "transport": "Bluetooth"},
]
EVIDENCE = {"physically tested", "automatically verified", "community reported", "experimental", "unsupported"}


def validate(entry):
    for key in ("id", "title", "steam_appid", "install_dir", "build_id", "version", "framework"):
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise ValueError(f"Registry field {key} requires a nonempty string")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", entry["id"]) or not entry["steam_appid"].isdigit():
        raise ValueError("Invalid adapter ID or Steam application ID")
    if Path(entry["install_dir"]).name != entry["install_dir"] or entry["install_dir"] in (".", ".."):
        raise ValueError("Invalid Steam installation directory")
    for key in ("scope", "limitations"):
        if not isinstance(entry.get(key), list) or not all(isinstance(s, str) and s for s in entry[key]):
            raise ValueError(f"Registry field {key} requires a list of descriptions")
    if entry["availability"] not in {"available", "research"}:
        raise ValueError("Unknown adapter availability")
    original, output = entry["originals"], entry["outputs"]
    if not isinstance(original, dict) or not isinstance(output, dict) or set(original) != set(output):
        raise ValueError("Input and output path sets differ")
    if entry["availability"] == "available" and (not original or not entry["build_id"].isdigit()):
        raise ValueError("An available recipe needs a numeric build and exact hashes")
    legacy = entry.get("legacy_outputs", {})
    if legacy and (legacy.keys() != original.keys() or not all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in legacy.values())):
        raise ValueError("Invalid historical output fingerprint")
    for name in original:
        path = PurePosixPath(name)
        if path.is_absolute() or not path.parts or ".." in path.parts or str(path) != name or "\\" in name:
            raise ValueError(f"Unsafe registry path {name}")
        hashes = [output[name]] if original[name] is None else [original[name], output[name]]
        if not all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes):
            raise ValueError(f"Invalid SHA-256 for {name}")


def catalog():
    result = {}
    steam_ids = set()
    for file in sorted(ADAPTERS.glob("*/data.json")):
        entry = json.loads(file.read_text())
        entry.setdefault("availability", "available")
        validate(entry)
        key = entry["id"]
        if key != file.parent.name or key in result or entry["steam_appid"] in steam_ids:
            raise ValueError(f"Conflicting registry identity for {key}")
        entry.update(controllers=PROFILES, os="macOS (Steam)", physical_acceptance="pending for this release")
        entry.setdefault("verification", "automatically verified" if entry["availability"] == "available" else "unsupported")
        if entry["verification"] not in EVIDENCE:
            raise ValueError(f"Unknown evidence category for {key}")
        result[key] = entry
        steam_ids.add(entry["steam_appid"])
    return result
