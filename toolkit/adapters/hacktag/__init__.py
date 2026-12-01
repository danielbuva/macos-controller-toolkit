"""Rebuild the three input layers in a staging directory from pinned originals."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from .managed import build_managed
from .mapping import apply_mapping

PACKAGE = Path(__file__).parent
DATA = Path("Hacktag.app/Contents/Resources/Data")
MANAGER = DATA / "globalgamemanagers"
RESOURCES = DATA / "resources.assets"
ASSEMBLY = DATA / "Managed/Assembly-CSharp.dll"


def semantically_equal(expected, actual):
    """Unity round-trips serialized floats through binary32."""
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, float):
        return math.isclose(expected, actual, abs_tol=1e-7, rel_tol=1e-7)
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(
            semantically_equal(value, actual[key]) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(
            semantically_equal(a, b) for a, b in zip(expected, actual)
        )
    return expected == actual


def object_inventory(env):
    return {obj.path_id: (obj.type.name, obj.get_raw_data()) for obj in env.objects}


def find_input(env, is_runtime):
    if len(env.assets) != 1 or env.assets[0].unity_version != "2018.4.30f1":
        raise ValueError("Unsupported Hacktag Unity serialization version")
    kind = "TextAsset" if is_runtime else "InputManager"
    selected = []
    for obj in env.objects:
        if obj.type.name != kind:
            continue
        tree = obj.read_typetree()
        if not is_runtime or tree.get("m_Name") == "Inputs":
            selected.append((obj, tree))
    if len(selected) != 1:
        raise ValueError(f"Expected one matching {kind}, found {len(selected)}")
    return selected[0]


def build_table(source, output, mapping, *, is_runtime):
    import UnityPy

    env = UnityPy.load(str(source))
    obj, tree = find_input(env, is_runtime)
    obj_id = obj.path_id
    before = object_inventory(env)
    # Materialize all objects before serializing so untouched object bodies survive exactly.
    for item in env.objects:
        item.set_raw_data(before[item.path_id][1])
    if is_runtime:
        payload = json.loads(tree["m_Script"])
        apply_mapping(payload, mapping, name_key="name")
        tree["m_Script"] = json.dumps(payload, indent=4, ensure_ascii=False) + "\n"
    else:
        apply_mapping(tree, mapping)
    obj.save_typetree(tree)
    output.write_bytes(env.file.save())
    generated = UnityPy.load(str(output))
    after = object_inventory(generated)
    if before.keys() != after.keys() or {k for k in before if before[k] != after[k]} != {obj_id}:
        raise ValueError(f"Unexpected object changes in {source.name}")
    verified_obj, verified_tree = find_input(generated, is_runtime)
    if verified_obj.path_id != obj_id or not semantically_equal(tree, verified_tree):
        raise ValueError(f"Generated {source.name} failed input mapping verification")


def check_hashes(root, expected):
    for relative, digest in expected.items():
        file = root / relative
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unrecognized Hacktag file: {relative}")


def build(root: Path, stage: Path):
    root, stage = root.resolve(strict=True), stage.resolve()
    if root == stage or root in stage.parents or stage in root.parents:
        raise ValueError("Staging must be separate from game files")
    if stage.exists() and any(stage.iterdir()):
        raise ValueError("Staging requires an empty directory")
    recipe = json.loads((PACKAGE / "data.json").read_text())
    check_hashes(root, recipe["originals"])
    mapping = json.loads((PACKAGE / "mapping.json").read_text())
    for relative in (MANAGER, ASSEMBLY):
        (stage / relative).parent.mkdir(parents=True, exist_ok=True)
    build_table(root / MANAGER, stage / MANAGER, mapping, is_runtime=False)
    build_table(root / RESOURCES, stage / RESOURCES, mapping, is_runtime=True)
    build_managed(root / ASSEMBLY, stage / ASSEMBLY)
    check_hashes(stage, recipe["outputs"])
