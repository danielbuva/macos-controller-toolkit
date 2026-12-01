"""Hacktag action transformations from the original controller patch."""

from __future__ import annotations

import copy
from typing import Any

AXIS_ACTIONS = {
    "Move Horizontal": "Move_Horizontal",
    "Move Vertical": "Move_Vertical",
    "Camera Horizontal": "Camera_Horizontal",
    "Camera Vertical": "Camera_Vertical",
    "Minigame Horizontal": "Minigame_Horizontal",
    "Minigame Vertical": "Minigame_Vertical",
}
BUTTON_ACTIONS = {
    "Use / Confirm (South)": "Use",
    "Cancel / Back (East)": "Cancel",
    "Hack (West)": "Hack",
    "Skill (North)": "Skill",
    "Fast Travel Right / Right Bumper": "FastTravel_Right",
    "Fast Travel Left / Left Bumper": "FastTravel_Left",
    "Run / Right Trigger": "Run",
    "Dialog / Left Trigger": "Dialog",
    "Menu / Pause / Start": "Start",
    "Help / View / Select": "Help",
    "Help Right / Right Bumper": "HelpRight",
    "Help Left / Left Bumper": "HelpLeft",
    "Delete / North": "Delete",
}
DPAD_ACTIONS = {
    "Minigame Up": "Minigame_Up",
    "Minigame Down": "Minigame_Down",
    "Minigame Left": "Minigame_Left",
    "Minigame Right": "Minigame_Right",
}


def action_index(tree: dict[str, Any], name_key: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for entry in tree["m_Axes"]:
        name = entry[name_key]
        if name in result:
            raise ValueError(f"Duplicate Unity input action: {name}")
        result[name] = entry
    return result


def set_axis(entry: dict[str, Any], source_axis: int, invert: bool, player: int, dead: float = 0.1) -> None:
    entry.update(
        negativeButton="",
        positiveButton="",
        altNegativeButton="",
        altPositiveButton="",
        gravity=1000.0,
        dead=dead,
        sensitivity=1.0,
        snap=False,
        invert=invert,
        type=2,
        axis=source_axis - 1,
        joyNum=player,
    )


def set_button(entry: dict[str, Any], source_button: int, player: int) -> None:
    entry.update(
        negativeButton="",
        positiveButton=f"joystick {player} button {source_button - 1}",
        altNegativeButton="",
        altPositiveButton="",
        gravity=1000.0,
        dead=0.001,
        sensitivity=1000.0,
        snap=True,
        invert=False,
        type=0,
        axis=0,
        joyNum=player,
    )


def apply_mapping(
    tree: dict[str, Any], config: dict[str, Any], name_key: str = "m_Name"
) -> dict[str, Any]:
    # Unity combines duplicate axes with the same name by using the value with
    # the greatest absolute magnitude. Keep one primary Move axis and rebuild
    # one D-pad duplicate on every run, so sticks and hats both navigate menus.
    move_names = {
        f"Move_Horizontal_P{player}" for player in (1, 2)
    } | {
        f"Move_Vertical_P{player}" for player in (1, 2)
    }
    seen_move: set[str] = set()
    normalized_axes: list[dict[str, Any]] = []
    for entry in tree["m_Axes"]:
        name = entry[name_key]
        if name in move_names:
            if name in seen_move:
                continue
            seen_move.add(name)
        normalized_axes.append(entry)
    tree["m_Axes"] = normalized_axes
    entries = action_index(tree, name_key)
    snapshot: dict[str, Any] = {}
    for player in (1, 2):
        controller_key = config["players"][f"player_{player}_controller"]
        mapping = config["controllers"][controller_key]["mapping"]
        for label, base_name in AXIS_ACTIONS.items():
            name = f"{base_name}_P{player}"
            if name not in entries:
                raise ValueError(f"Hacktag input action is missing: {name}")
            setting = mapping["axes"][label]
            set_axis(entries[name], setting["source_axis"], setting["invert"], player)
        for label, base_name in BUTTON_ACTIONS.items():
            name = f"{base_name}_P{player}"
            if name not in entries:
                raise ValueError(f"Hacktag input action is missing: {name}")
            set_button(entries[name], mapping["buttons"][label], player)
        for label, base_name in DPAD_ACTIONS.items():
            name = f"{base_name}_P{player}"
            if name not in entries:
                raise ValueError(f"Hacktag input action is missing: {name}")
            setting = mapping["dpad"][label]
            set_axis(
                entries[name],
                setting["source_axis"],
                setting["pole"] == "negative",
                player,
                dead=0.2,
            )
        horizontal_dpad_axis = copy.deepcopy(entries[f"Move_Horizontal_P{player}"])
        horizontal_dpad = mapping["dpad"]["Minigame Right"]
        set_axis(
            horizontal_dpad_axis,
            horizontal_dpad["source_axis"],
            False,
            player,
            dead=0.2,
        )
        tree["m_Axes"].append(horizontal_dpad_axis)
        vertical_dpad_axis = copy.deepcopy(entries[f"Move_Vertical_P{player}"])
        vertical_dpad = mapping["dpad"]["Minigame Up"]
        set_axis(
            vertical_dpad_axis,
            vertical_dpad["source_axis"],
            vertical_dpad["pole"] == "negative",
            player,
            dead=0.2,
        )
        tree["m_Axes"].append(vertical_dpad_axis)
        snapshot[f"player_{player}"] = {
            "controller": controller_key,
            "mapping": mapping,
        }
    return snapshot
