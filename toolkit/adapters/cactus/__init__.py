"""Staged Assault Android Cactus transforms ported from the companion patch."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from .. import _rewired as rw

DATA = Path("cactus_osx.app/Contents/Resources/Data")
PROFILE = 7688
INPUT_MANAGER = 8066
SINGLE_ACTION_ELEMENT_IDS = {
    "Advance": 4,
    "Cancel": 5,
    "Toggle": 6,
    "Retry": 7,
    "Select": 12,
    "Menu": 13,
}
PAIR_ACTION_ELEMENT_IDS = {"Swap": (8, 9), "Fire": (10, 11), "Revive": (14, 15)}


def load_button_sources(config: dict, controller: str) -> dict[int, int]:
    values = config["controllers"][controller]["actions"]
    required = set(SINGLE_ACTION_ELEMENT_IDS) | set(PAIR_ACTION_ELEMENT_IDS)
    missing = required - set(values)
    if missing:
        raise ValueError(f"Missing {controller} action settings: {sorted(missing)}")
    result = {}
    for name, element_id in SINGLE_ACTION_ELEMENT_IDS.items():
        value = values[name]
        if type(value) is not int or not 0 <= value <= 127:
            raise ValueError(f"Invalid {controller}.{name} input number: {value!r}")
        result[element_id] = value
    for name, element_ids in PAIR_ACTION_ELEMENT_IDS.items():
        pair = values[name]
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"{controller}.{name} must contain exactly two input numbers")
        for element_id, value in zip(element_ids, pair):
            if type(value) is not int or not 0 <= value <= 127:
                raise ValueError(f"Invalid {controller}.{name} input number: {value!r}")
            result[element_id] = value
    return result



def patch_controller_profile(tree, config):
    pro3_config = config["controllers"]["pro3"]
    ultimate_config = config["controllers"]["ultimate2"]
    pro3_button_sources = load_button_sources(config, "pro3")
    ultimate_button_sources = load_button_sources(config, "ultimate2")
    if tree.get("m_Name") != "8BitdoSN30Pro":
        raise ValueError("Unexpected Rewired map object; refusing to patch")

    criteria = tree["osx"]["matchingCriteria"]
    expected = {"axisCount": 6, "buttonCount": -1}
    for key, value in expected.items():
        if criteria.get(key) != value:
            raise ValueError(f"Unexpected original OSX criterion {key}: {criteria.get(key)!r}")
    if criteria.get("productId") not in (
        [0x6001, 0x6000],  # shipped SN30/SF30 table
        [0x6009, 0x6000],  # earlier Pro 3 alias patch
        [0x6009, 0x6012],  # already-modern table
    ):
        raise ValueError(f"Unexpected original OSX product IDs: {criteria.get('productId')!r}")

    criteria["productName_useRegex"] = 0
    criteria["productName"] = ["8BitDo Pro 3", "8BitDo Ultimate 2 Wireless"]
    criteria["manufacturer"] = []
    criteria["productId"] = [0x6009, 0x6012]
    criteria["vendorId"] = [0x2DC8, 0x2DC8]

    buttons = {entry["elementIdentifier"]: entry for entry in tree["osx"]["elements"]["buttons"]}
    # Raw HID layout captured in the legacy adapter.
    button_sources = {
        4: 0,   # B <- raw button 1
        5: 1,   # A <- raw button 2
        6: 2,   # Y <- raw button 3
        7: 3,   # X <- raw button 4
        8: 4,   # L1
        10: 5,  # R1
        12: 6,  # Select
        13: 7,  # Start / Pause
        14: 9,  # Left stick click
        15: 10, # Right stick click
    }
    for element_id, source_button in button_sources.items():
        entry = buttons[element_id]
        entry["sourceType"] = 0
        entry["sourceButton"] = source_button

    # Triggers are analog HID axes, not buttons, on both modern controllers.
    for element_id, other_axis in {9: 2, 11: 3}.items():
        entry = buttons[element_id]
        entry["sourceType"] = 1
        entry["sourceButton"] = 0
        entry["sourceStick"] = 0
        entry["sourceAxis"] = 3  # OSXAxis.Other
        entry["sourceOtherAxis"] = other_axis
        entry["sourceAxisPole"] = 0
        entry["axisDeadZone"] = 0.01

    # Unity 2017's macOS player can still enumerate these controllers even when
    # the bundled SDL2 and Rewired native HID drivers cannot. Give Rewired's
    # Unity/fallback backend its own explicit match and element table. Regexes
    # tolerate Unity versions which duplicate the product name in the string.
    fallback = tree["fallback_OSX"]
    fallback_criteria = fallback["matchingCriteria"]
    fallback_criteria["productName_useRegex"] = 1
    fallback_criteria["productName"] = [pro3_config["name_regex"]]
    fallback_buttons = {
        entry["elementIdentifier"]: entry for entry in fallback["elements"]["buttons"]
    }
    # Retain the legacy Unity layout for this device.
    for element_id, source_button in pro3_button_sources.items():
        entry = fallback_buttons[element_id]
        entry["sourceType"] = 0
        entry["sourceButton"] = source_button
        entry["sourceAxis"] = 0
        entry["sourceAxisPole"] = 0
        entry["axisDeadZone"] = 0.0

    # The Ultimate 2 has a different face-button order under the same Unity
    # backend, so store it as an explicit controller variant rather than sharing
    # the Pro 3 record. Preserve the shipped legacy Windows-mode variant.
    ultimate_variant = next(
        (v for v in fallback["variants"] if v.get("description") == "8BitDo Ultimate 2 Bluetooth"),
        None,
    )
    if ultimate_variant is None:
        ultimate_variant = copy.deepcopy(fallback["variants"][0])
        fallback["variants"].append(ultimate_variant)
    ultimate_variant["description"] = "8BitDo Ultimate 2 Bluetooth"
    ultimate_criteria = ultimate_variant["matchingCriteria"]
    ultimate_criteria["productName_useRegex"] = 1
    ultimate_criteria["productName"] = [ultimate_config["name_regex"]]
    ultimate_criteria["disabled"] = 0
    ultimate_variant["elements"] = copy.deepcopy(fallback["elements"])
    ultimate_buttons = {
        entry["elementIdentifier"]: entry
        for entry in ultimate_variant["elements"]["buttons"]
    }
    for element_id, source_button in ultimate_button_sources.items():
        entry = ultimate_buttons[element_id]
        entry["sourceType"] = 0
        entry["sourceButton"] = source_button
        entry["sourceAxis"] = 0
        entry["sourceAxisPole"] = 0
        entry["axisDeadZone"] = 0.0



def build(root: Path, stage: Path) -> None:
    rw.require_stage(root, stage)
    config = json.loads(Path(__file__).with_name("mappings.json").read_text())
    data = root / DATA
    generator = rw.type_tree_generator(data, "2017.4.24f1")
    asset = rw.load_asset(data / "sharedassets0.assets", data, generator)
    before = rw.inventory(asset)
    obj, node, tree = rw.read_object(asset, PROFILE)
    manager_obj, manager_node, manager = rw.read_object(asset, INPUT_MANAGER)
    patch_controller_profile(tree, config)
    values = manager["_userData"]["configVars"]
    if values["osx_primaryInputSource"] not in (0, 10, 100):
        raise ValueError("Unexpected macOS input backend")
    # Retain source diagnostics and screen settings while selecting Unity input.
    values["osx_primaryInputSource"] = 100
    obj.save_typetree(tree, nodes=node)
    manager_obj.save_typetree(manager, nodes=manager_node)
    rw.save_verified(asset, before, {PROFILE: tree, INPUT_MANAGER: manager}, [],
                     stage / DATA / "sharedassets0.assets", data, generator)
