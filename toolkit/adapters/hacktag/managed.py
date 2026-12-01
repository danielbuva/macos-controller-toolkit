"""Restrict controller reads to Unity's named inputs in one fingerprinted assembly."""

from __future__ import annotations

import struct
from pathlib import Path

READERS = ("GetAxis", "GetAxisRaw", "GetButton", "GetButtonDown", "GetButtonUp")
WRAPPERS = ("InputInterface", "XInputInterface")


def signature(name, *, instance):
    # ECMA-335: instance/static, one argument, single/bool result, string argument.
    return bytes((0x20 if instance else 0, 1, 0x0C if name.startswith("GetAxis") else 2, 0x0E))


def redirects(pe):
    """Resolve both ends of every call from the installed assembly's metadata."""
    tokens = {}
    for index, member in enumerate(pe.net.mdtables.MemberRef.rows, 1):
        owner = member.Class.row
        if str(getattr(owner, "TypeNamespace", "")) != "UnityEngine" or str(owner.TypeName) != "Input":
            continue
        if str(owner.ResolutionScope.row.Name) != "UnityEngine.CoreModule":
            continue
        name = str(member.Name)
        if name in READERS and member.Signature.value == signature(name, instance=False):
            if name in tokens:
                raise ValueError(f"Ambiguous Unity input binding for {name}")
            tokens[name] = 0x0A000000 | index
    if set(tokens) != set(READERS):
        raise ValueError("Missing a Unity controller input binding")
    regions = {}
    for owner in pe.net.mdtables.TypeDef.rows:
        typename = str(owner.TypeName)
        if str(owner.TypeNamespace) != "xl.Game.Inputs" or typename not in WRAPPERS:
            continue
        for item in owner.MethodList:
            method = item.row
            name = str(method.Name)
            if name not in READERS or method.Signature.value != signature(name, instance=True):
                continue
            key = (typename, name)
            if key in regions:
                raise ValueError("Ambiguous controller input reader")
            # ldarg.1; call UnityEngine.Input.<name>(string); ret
            replacement = bytes((3, 0x28)) + struct.pack("<I", tokens[name]) + bytes((0x2A,))
            header = pe.get_data(method.Rva, 12)
            kind = header[0] & 3
            if kind == 2:
                size, length = 1, header[0] >> 2
            elif kind == 3:
                size = (int.from_bytes(header[:2], "little") >> 12) * 4
                length = int.from_bytes(header[4:8], "little")
                if size < 12:
                    raise ValueError("Invalid managed method header length")
            else:
                raise ValueError("Unrecognized managed method header")
            if len(replacement) > length:
                raise ValueError("Controller reader is too short")
            regions[key] = (pe.get_offset_from_rva(method.Rva) + size, replacement)
    if set(regions) != {(owner, name) for owner in WRAPPERS for name in READERS}:
        raise ValueError("Expected ten named controller input readers")
    return regions


def verify_boundaries(before, after, regions):
    if len(before) != len(after):
        raise ValueError("Changed assembly size")
    end = 0
    for offset, replacement in sorted(regions.values()):
        limit = offset + len(replacement)
        if offset < end or limit > len(after) or before[end:offset] != after[end:offset]:
            raise ValueError("Unexpected change outside an input reader")
        if after[offset:limit] != replacement:
            raise ValueError("Input reader failed verification")
        end = limit
    if before[end:] != after[end:]:
        raise ValueError("Unexpected change after the last input reader")


def build_managed(source: Path, output: Path):
    import dnfile

    original = source.read_bytes()
    with dnfile.dnPE(data=original) as assembly:
        regions = redirects(assembly)
    result = bytearray(original)
    for offset, replacement in regions.values():
        result[offset:offset + len(replacement)] = replacement
    output.write_bytes(result)
    emitted = output.read_bytes()
    with dnfile.dnPE(data=emitted) as assembly:
        if redirects(assembly) != regions:
            raise ValueError("Managed controller binding metadata changed")
    verify_boundaries(original, emitted, regions)
