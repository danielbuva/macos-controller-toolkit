"""Read local Rewired records and verify the object boundaries of staged Unity assets."""

from __future__ import annotations

import copy
import hashlib
import math
from pathlib import Path


def metadata_fingerprint(data: Path) -> str:
    """Hash the exact names and bytes read by the type-tree generator."""
    manifest = hashlib.sha256()
    managed = data / "Managed"
    if managed.is_symlink() or not managed.is_dir():
        raise ValueError("A regular Managed directory is required")
    files = sorted(managed.glob("*.dll")) + [data / "globalgamemanagers.assets"]
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or linked Unity metadata file: {path.name}")
        manifest.update(path.relative_to(data).as_posix().encode("utf-8") + b"\0")
        manifest.update(hashlib.sha256(path.read_bytes()).digest())
    return manifest.hexdigest()


def type_tree_generator(data: Path, version: str):
    from UnityPy.helpers import TypeTreeHelper
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

    generator = TypeTreeGenerator(version)
    generator.load_local_dll_folder(str(data / "Managed"))
    # Use the Python reader with our corrected generated MonoBehaviour trees.
    TypeTreeHelper.read_typetree_boost = None
    return generator


def _fix_tree(node):
    # Old Rewired metadata requires alignment for Behaviour.m_Enabled. Some
    # generated arrays of strings are incorrectly described as scalar strings.
    if node.m_Name == "m_Enabled":
        node.m_MetaFlag = 16384
    if node.m_Type == "string" and node.m_Children:
        array = node.m_Children[0]
        if len(array.m_Children) > 1 and array.m_Children[1].m_Type == "string":
            node.m_Type = "vector"
    for child in node.m_Children:
        _fix_tree(child)


def load_asset(path: Path, data: Path, generator):
    import UnityPy

    env = UnityPy.load(str(path), str(data / "globalgamemanagers.assets"))
    env.typetree_generator = generator
    return next(file for file in env.files.values() if file.name == path.name)


def read_object(asset, path_id):
    obj = asset.objects[path_id]
    if obj.type.name != "MonoBehaviour":
        raise ValueError(f"Expected a Rewired MonoBehaviour at object {path_id}")
    node = obj.generate_monobehaviour_node()
    _fix_tree(node)
    return obj, node, obj.read_typetree(nodes=node)


def inventory(asset):
    return {
        key: (obj.type.name, hashlib.sha256(obj.get_raw_data()).digest())
        for key, obj in asset.objects.items()
    }


def verify_inventory(before, after, edited, added=()):
    if after.keys() != before.keys() | set(added) or set(added) & before.keys():
        raise ValueError("Unexpected object inventory after rebuilding Unity asset")
    differences = {key for key in before if before[key] != after[key]}
    if differences - set(edited) or any(before[k][0] != after[k][0] for k in differences):
        raise ValueError(f"Unexpected object changes after rebuilding Unity asset: {sorted(differences)}")


def same_tree(left, right):
    # The Unity writer rounds Python float64 values to the field's float32.
    if isinstance(left, float):
        return isinstance(right, float) and math.isclose(left, right, rel_tol=1e-7, abs_tol=1e-12)
    if isinstance(left, dict):
        return isinstance(right, dict) and left.keys() == right.keys() and all(
            same_tree(value, right[key]) for key, value in left.items()
        )
    if isinstance(left, list):
        return isinstance(right, list) and len(left) == len(right) and all(
            same_tree(a, b) for a, b in zip(left, right)
        )
    return left == right


def save_verified(asset, before, expected, added, output, data, generator):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(asset.save())
    verified = load_asset(output, data, generator)
    verify_inventory(before, inventory(verified), set(expected) - set(added), added)
    for path_id, tree in expected.items():
        _, _, decoded = read_object(verified, path_id)
        if not same_tree(tree, decoded):
            raise ValueError(f"Staged Rewired object {path_id} failed semantic verification")


def clone_profile(asset, source, node, tree, path_id):
    if path_id in asset.objects:
        raise ValueError(f"New controller object ID {path_id} is already in use")
    new_obj = copy.copy(source)
    new_obj.path_id = path_id
    asset.objects[path_id] = new_obj
    new_obj.save_typetree(tree, nodes=node)


def require_stage(root: Path, stage: Path):
    root, stage = root.resolve(strict=True), stage.resolve()
    if root == stage or root in stage.parents or stage in root.parents:
        raise ValueError("Build output must be in a separate staging directory")
