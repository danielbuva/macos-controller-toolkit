"""Locally authored examples. No game files or controller hardware needed."""

import json
import tempfile
import unittest
from pathlib import Path

from toolkit.adapters import hacktag
from toolkit.adapters.hacktag import managed, mapping


class HacktagTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads((hacktag.PACKAGE / "mapping.json").read_text())

    @staticmethod
    def table(key):
        names = [*mapping.AXIS_ACTIONS.values(), *mapping.BUTTON_ACTIONS.values(), *mapping.DPAD_ACTIONS.values()]
        return {"m_Axes": [{key: f"{name}_P{p}"} for p in (1, 2) for name in names] + [{key: "Other", "custom": True}]}

    def test_two_tables_share_player_specific_actions(self):
        for key in ("name", "m_Name"):
            table = self.table(key)
            mapping.apply_mapping(table, self.profile, key)
            rows = table["m_Axes"]
            lookup = {row[key]: row for row in rows}
            self.assertEqual(lookup["Start_P1"]["positiveButton"], "joystick 1 button 11")
            self.assertEqual(lookup["Use_P1"]["positiveButton"], "joystick 1 button 1")
            self.assertEqual(lookup["Use_P2"]["positiveButton"], "joystick 2 button 0")
            self.assertEqual(lookup["Other"], {key: "Other", "custom": True})
            self.assertEqual([x["axis"] for x in rows if x[key] == "Move_Horizontal_P1"], [0, 4])
            self.assertEqual([x["axis"] for x in rows if x[key] == "Move_Vertical_P2"], [1, 5])
            first = json.dumps(table)
            mapping.apply_mapping(table, self.profile, key)
            self.assertEqual(json.dumps(table), first)

    def test_missing_or_ambiguous_named_action(self):
        for rows in ([], [{"name": "Other"}, {"name": "Other"}]):
            with self.assertRaises(ValueError):
                mapping.apply_mapping({"m_Axes": rows}, self.profile, "name")

    def test_whole_file_boundary_check(self):
        spans = {("wrapper", "A"): (2, b"ab"), ("wrapper", "B"): (8, b"xy")}
        before = bytes(12)
        expected = bytearray(before)
        expected[2:4] = b"ab"
        expected[8:10] = b"xy"
        managed.verify_boundaries(before, expected, spans)
        for index in range(len(expected)):
            broken = expected.copy()
            broken[index] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                managed.verify_boundaries(before, broken, spans)
        with self.assertRaises(ValueError):
            managed.verify_boundaries(before, expected[:-1], spans)

    def test_unknown_files_rejected_prior_to_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, stage = Path(tmp) / "source", Path(tmp) / "output"
            package = json.loads((hacktag.PACKAGE / "data.json").read_text())
            for relative in package["originals"]:
                source = root / relative
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b"unsupported")
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                hacktag.build(root, stage)
            self.assertFalse(stage.exists())
