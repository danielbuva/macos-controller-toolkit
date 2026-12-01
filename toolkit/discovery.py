"""Read local Steam KeyValues manifests and macOS HID identity properties."""
import hashlib
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

from .registry import PROFILES

STEAM = Path.home() / "Library/Application Support/Steam"
TOKEN = re.compile(r'\s+|//[^\n]*|"(?:\\.|[^"\\])*"|[{}]')


def keyvalues(path):
    """Read the quoted, nested subset used by Steam's library/app manifests."""
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("Steam metadata exceeds the size limit")
    source = path.read_text(encoding="utf-8-sig")
    stack = [{}]
    key = None
    pos = 0
    for match in TOKEN.finditer(source):
        if match.start() != pos:
            raise ValueError("Unrecognized Steam metadata")
        pos = match.end()
        token = match.group()
        if token.isspace() or token.startswith("//"):
            continue
        if token == "}":
            if len(stack) == 1 or key is not None:
                raise ValueError("Unbalanced Steam metadata")
            stack.pop()
        elif token == "{":
            if key is None or len(stack) > 32:
                raise ValueError("Invalid Steam metadata section")
            child = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        else:
            value = re.sub(r'\\(["\\])', r'\1', token[1:-1])
            if key is None:
                key = value.casefold()
                if key in stack[-1]:
                    raise ValueError("Duplicate Steam metadata field")
            else:
                stack[-1][key] = value
                key = None
    if pos != len(source) or len(stack) != 1 or key is not None:
        raise ValueError("Incomplete Steam metadata")
    return stack[0]


def libraries(steam):
    paths = [steam]
    config = steam / "steamapps/libraryfolders.vdf"
    if config.is_file():
        folders = keyvalues(config).get("libraryfolders", {})
        if not isinstance(folders, dict):
            raise ValueError("Invalid library list")
        for key, value in folders.items():
            if key.isdecimal():
                location = value.get("path") if isinstance(value, dict) else value
                if isinstance(location, str) and Path(location).is_absolute():
                    paths.append(Path(location))
    return list(dict.fromkeys(p.resolve() for p in paths))


def manifest(entry, root):
    if root.name != entry["install_dir"] or root.parent.name != "common":
        raise ValueError(f"Select steamapps/common/{entry['install_dir']} in the Steam library")
    path = root.parent.parent / f"appmanifest_{entry['steam_appid']}.acf"
    state = keyvalues(path).get("appstate", {})
    if not isinstance(state, dict) or (state.get("appid"), state.get("installdir")) != (entry["steam_appid"], root.name):
        raise ValueError("Steam metadata does not identify the selected installation")
    if not root.is_dir() or root.is_symlink():
        raise ValueError("The game installation must be a local directory")
    if state.get("stateflags") != "4" or state.get("targetbuildid", state.get("buildid")) not in ("0", state.get("buildid")):
        raise ValueError("Finish any pending Steam download or update first")
    return state


def state_directory(root, appid):
    identity = hashlib.sha256(os.fsencode(root.resolve())).hexdigest()
    return Path.home() / "Library/Application Support/Controller Toolkit/Installs" / appid / identity


def check_idle(root):
    # The executable column includes its full bundle path on macOS. No signaling.
    process = subprocess.run(["/bin/ps", "-axww", "-o", "comm="], capture_output=True, text=True, check=True)
    prefix = str(root.resolve()) + "/"
    if any(line.strip().startswith(prefix) for line in process.stdout.splitlines()):
        raise ValueError("Quit the game before changing its files")


def hid_devices(records):
    devices = []
    for record in records:
        if record.get("GCSyntheticDevice"):
            continue
        usage_pairs = [(record.get("PrimaryUsagePage"), record.get("PrimaryUsage"))]
        usage_pairs += [(p.get("DeviceUsagePage"), p.get("DeviceUsage")) for p in record.get("DeviceUsagePairs", [])]
        if not any(page == 1 and usage in {4, 5, 8} for page, usage in usage_pairs):
            continue
        vendor, product = record.get("VendorID"), record.get("ProductID")
        if not isinstance(vendor, int) or not isinstance(product, int):
            continue
        vid, pid = f"{vendor:04X}", f"{product:04X}"
        transport = str(record.get("Transport", "unknown"))
        profile = next((p for p in PROFILES if (vid, pid) == (p["vendor_id"], p["product_id"])
                        and transport.casefold() in {"bluetooth", "bluetooth low energy"}), {})
        devices.append({"model": profile.get("model") or record.get("Product") or "Unknown controller",
                        "vendor_id": vid, "product_id": pid, "transport": transport, "recognized": bool(profile)})
    return devices


def controllers():
    if sys.platform != "darwin":
        raise ValueError("Connected controller detection requires macOS")
    result = subprocess.run(["/usr/sbin/ioreg", "-a", "-r", "-c", "IOHIDDevice", "-d", "1"],
                            capture_output=True, check=True, timeout=15)
    return hid_devices(plistlib.loads(result.stdout))
