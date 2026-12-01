"""Build two independent Cuphead hardware profiles while preserving shipped profiles."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .. import _rewired as rw

DATA = Path("Cuphead.app/Contents/Resources/Data")
SOURCE_PROFILE = 1188
DATABASE = 1185
INPUT_MANAGER = 1533
METADATA_SHA256 = "58d9b11cda8640bfb690b11ed4aa32b8b6bba9af9ba37a17dea2d23616529e8d"

# Appended object IDs and independent toolkit-owned GUIDs. In particular,
# reusing the shipped Elecom GUID makes saved controller assignments ambiguous.
PROFILES = {
    "pro3": (1745, "ef6cd98b-0816-459f-97d2-da049bf2bf36"),
    "ultimate2": (1746, "cb6d54ed-7af7-489c-a379-ecf98863cb27"),
}
AXES = {"Left Stick X": 0, "Left Stick Y": 1, "Right Stick X": 2, "Right Stick Y": 3}
FACES = {"South / Xbox A": 4, "East / Xbox B": 5, "West / Xbox X": 6, "North / Xbox Y": 7}
BUTTONS = {
    "Left Bumper": 8,
    "Left Trigger": 9,
    "Right Bumper": 10,
    "Right Trigger": 11,
    "View / Select": 12,
    "Menu / Start": 13,
    "Left Stick Click": 14,
    "Right Stick Click": 15,
}
DPAD = {"Up": 16, "Right": 17, "Down": 18, "Left": 19}
POLES = {"positive": 0, "negative": 1}


def indexed(values: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {entry["elementIdentifier"]: entry for entry in values}


def apply_layout(elements: dict[str, Any], layout: dict[str, Any]) -> None:
    axes = indexed(elements["axes"])
    buttons = indexed(elements["buttons"])
    for name, element_id in AXES.items():
        setting = layout["axes"][name]
        axes[element_id].update(
            sourceType=1,
            sourceAxis=setting["source_axis"],
            sourceButton=0,
            invert=int(setting["invert"]),
            axisDeadZone=0.01,
        )
    for group, mapping in (("face_buttons", FACES), ("buttons", BUTTONS)):
        for name, element_id in mapping.items():
            buttons[element_id].update(
                sourceType=0,
                sourceAxis=0,
                sourceButton=layout[group][name],
                sourceAxisPole=0,
                axisDeadZone=0.0,
            )
    for name, element_id in DPAD.items():
        setting = layout["dpad"][name]
        buttons[element_id].update(
            sourceType=1,
            sourceButton=0,
            sourceAxis=setting["source_axis"],
            sourceAxisPole=POLES[setting["pole"]],
            axisDeadZone=0.0,
        )


def criteria_for(section: dict[str, Any], controller: dict[str, Any]) -> None:
    criteria = section["matchingCriteria"]
    criteria.update(
        axisCount=0,
        buttonCount=0,
        disabled=0,
        alwaysMatch=0,
        productName_useRegex=1,
        productName=[controller["name_regex"]],
        matchUnityVersion=0,
        matchUnityVersion_min="",
        matchUnityVersion_max="",
    )


def create_profile(original, controller, guid):
    tree = copy.deepcopy(original)
    tree.update(
        m_Name=controller["display_name"].replace(" ", ""),
        controllerName=controller["display_name"],
        editorControllerName=controller["display_name"],
        description="Modern 8BitDo Bluetooth layout",
        controllerGuid=guid,
    )
    # A cloned donor also carries unrelated native and platform matches.
    # Register only these two pads on the selected macOS fallback route.
    for backend, section in tree.items():
        if backend != "fallback_OSX" and isinstance(section, dict) and "matchingCriteria" in section:
            section["matchingCriteria"]["disabled"] = 1
            section["variants"] = []
    fallback = tree["fallback_OSX"]
    criteria_for(fallback, controller)
    apply_layout(fallback["elements"], controller["unity_fallback"])
    fallback["variants"] = []
    return tree


def build(root: Path, stage: Path) -> None:
    rw.require_stage(root, stage)
    config = json.loads(Path(__file__).with_name("mappings.json").read_text())
    data = root / DATA
    if rw.metadata_fingerprint(data) != METADATA_SHA256:
        raise ValueError("Cuphead's Unity metadata differs from the registered Steam build")
    generator = rw.type_tree_generator(data, "2017.4.9f1")
    asset = rw.load_asset(data / "resources.assets", data, generator)
    before = rw.inventory(asset)
    profile_obj, profile_node, original = rw.read_object(asset, SOURCE_PROFILE)
    registry_obj, registry_node, database = rw.read_object(asset, DATABASE)
    manager_obj, manager_node, manager = rw.read_object(asset, INPUT_MANAGER)
    source_profile = config["controller_profile"]
    if (original["m_Name"], original["controllerGuid"]) != (source_profile["name"], source_profile["guid"]):
        raise ValueError("Unexpected source controller profile")
    refs = database["hardwareJoystickMaps"]
    source_ref = {"m_FileID": 0, "m_PathID": SOURCE_PROFILE}
    if database["m_Name"] != "ControllerDataFiles" or refs.count(source_ref) != 1:
        raise ValueError("Unexpected Rewired controller database")
    expected = {DATABASE: database, INPUT_MANAGER: manager}
    for key, (path_id, guid) in PROFILES.items():
        controller = config["controllers"][key]
        tree = create_profile(original, controller, guid)
        rw.clone_profile(asset, profile_obj, profile_node, tree, path_id)
        refs.append({"m_FileID": 0, "m_PathID": path_id})
        expected[path_id] = tree
    values = manager["_userData"]["configVars"]
    values.update(
        osx_primaryInputSource=100,
        useSteamControllerSupport=0,
        autoAssignJoysticks=1,
        maxJoysticksPerPlayer=1,
        distributeJoysticksEvenly=1,
    )
    if "reassignJoystickToPreviousOwnerOnReconnect" in values:
        values["reassignJoystickToPreviousOwnerOnReconnect"] = 0
    manager_obj.save_typetree(manager, nodes=manager_node)
    registry_obj.save_typetree(database, nodes=registry_node)
    new_ids = [path_id for path_id, _ in PROFILES.values()]
    output = stage / DATA / "resources.assets"
    rw.save_verified(asset, before, expected, new_ids, output, data, generator)
