"""Staged Streets of Rogue transforms ported from the companion patch."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .. import _rewired as rw

DATA = Path("StreetsOfRogueMac.app/Contents/Resources/Data")
PROFILE_MARKER = "Codex modern 8BitDo"

AXIS_ELEMENTS = {"Move X": 0, "Move Y": 1, "Aim X": 2, "Aim Y": 3}
BUTTON_ELEMENTS = {
    "Interact / Confirm": 4,
    "Cancel / Back": 5,
    "Inventory / UI Extra (Y prompt)": 6,
    "Quests / UI Extra 2 (X prompt)": 7,
    "Previous Selection / Left Menu": 8,
    "Special Ability / Page Up": 9,
    "Next Selection / Right Menu": 10,
    "Attack / Page Down": 11,
    "Stats / Back Button": 12,
    "Menu / Pause": 13,
    "Next Level": 14,
    "Chat": 15,
}
DPAD_ELEMENTS = {
    "Select Up / Menu Up": 16,
    "Select Right / Menu Right": 17,
    "Select Down / Menu Down": 18,
    "Select Left / Menu Left": 19,
}
POLES = {"positive": 0, "negative": 1}
BACKENDS = {"native": 0, "sdl2": 10, "unity": 100}


def indexed(elements: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {entry["elementIdentifier"]: entry for entry in elements}


def apply_unity_layout(elements: dict[str, Any], layout: dict[str, Any]) -> None:
    axes = indexed(elements["axes"])
    buttons = indexed(elements["buttons"])
    for name, element_id in AXIS_ELEMENTS.items():
        entry = axes[element_id]
        setting = layout["axes"][name]
        entry["sourceType"] = 1
        entry["sourceAxis"] = setting["source_axis"]
        entry["invert"] = int(setting["invert"])
        entry["sourceButton"] = 0
        entry["axisDeadZone"] = 0.01
    for name, element_id in BUTTON_ELEMENTS.items():
        entry = buttons[element_id]
        entry["sourceType"] = 0
        entry["sourceButton"] = layout["buttons"][name]
        entry["sourceAxis"] = 0
        entry["sourceAxisPole"] = 0
        entry["axisDeadZone"] = 0.0
    for name, element_id in DPAD_ELEMENTS.items():
        entry = buttons[element_id]
        setting = layout["dpad"][name]
        entry["sourceType"] = 1
        entry["sourceButton"] = 0
        entry["sourceAxis"] = setting["source_axis"]
        entry["sourceAxisPole"] = POLES[setting["pole"]]
        entry["axisDeadZone"] = 0.0


def patch_controller_profile(tree, config):
    controllers = list(config["controllers"].items())
    base_key, base_controller = controllers[0]
    fallback = tree["fallback_OSX"]

    criteria = fallback["matchingCriteria"]
    criteria["disabled"] = 0
    criteria["productName_useRegex"] = 1
    criteria["productName"] = [base_controller["name_regex"]]
    fallback["description"] = f"{PROFILE_MARKER}: {base_key}"
    apply_unity_layout(fallback["elements"], base_controller["unity_fallback"])

    # Keep shipped variants, but replace only variants created by this patcher.
    shipped_variants = [
        variant
        for variant in fallback["variants"]
        if not str(variant.get("description", "")).startswith(PROFILE_MARKER)
    ]
    prototype = copy.deepcopy(shipped_variants[0]) if shipped_variants else {
        "description": "",
        "matchingCriteria": copy.deepcopy(criteria),
        "elements": copy.deepcopy(fallback["elements"]),
    }
    patched_variants = []
    for key, controller in controllers[1:]:
        variant = copy.deepcopy(prototype)
        variant["description"] = f"{PROFILE_MARKER}: {key}"
        variant_criteria = variant["matchingCriteria"]
        variant_criteria["disabled"] = 0
        variant_criteria["productName_useRegex"] = 1
        variant_criteria["productName"] = [controller["name_regex"]]
        variant["elements"] = copy.deepcopy(fallback["elements"])
        apply_unity_layout(variant["elements"], controller["unity_fallback"])
        patched_variants.append(variant)
    fallback["variants"] = shipped_variants + patched_variants

    # Record the modern identities in the native hardware table as well as the
    # retained Unity fallback records.
    native = tree["osx"]["matchingCriteria"]
    native["productName_useRegex"] = 0
    native["productName"] = [item["display_name"] for _, item in controllers]
    native["manufacturer"] = []
    native["vendorId"] = [int(item["vendor_id"]) for _, item in controllers]
    native["productId"] = [int(item["product_id"]) for _, item in controllers]


def patch_input_manager(config_vars, config):
    requested_backend = config["rewired"]["macos_backend"]
    old_backend = config_vars["osx_primaryInputSource"]
    if old_backend not in BACKENDS.values():
        raise ValueError(f"Unexpected existing macOS input backend value: {old_backend!r}")
    config_vars["osx_primaryInputSource"] = BACKENDS[requested_backend]
    config_vars["useSteamControllerSupport"] = int(
        config["rewired"]["steam_controller_support"]
    )
    config_vars["platformVars_osxStandalone"]["useAppleGameController"] = int(
        config["rewired"]["apple_game_controller"]
    )
    config_vars["reassignJoystickToPreviousOwnerOnReconnect"] = int(
        config["rewired"]["reassign_joystick_to_previous_owner_on_reconnect"]
    )


def build(root: Path, stage: Path) -> None:
    rw.require_stage(root, stage)
    config = json.loads(Path(__file__).with_name("mappings.json").read_text())
    data = root / DATA
    generator = rw.type_tree_generator(data, "2022.3.60f1")
    for filename, path_id in (("sharedassets0.assets", 48446), ("level0", 19614)):
        asset = rw.load_asset(data / filename, data, generator)
        before = rw.inventory(asset)
        obj, node, tree = rw.read_object(asset, path_id)
        if filename == "sharedassets0.assets":
            if tree["m_Name"] != config["controller_profile"]["name"] or tree["controllerGuid"] != config["controller_profile"]["guid"]:
                raise ValueError("Unexpected Rewired source controller profile")
            patch_controller_profile(tree, config)
        else:
            patch_input_manager(tree["_userData"]["configVars"], config)
        obj.save_typetree(tree, nodes=node)
        rw.save_verified(asset, before, {path_id: tree}, [], stage / DATA / filename, data, generator)
