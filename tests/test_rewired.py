"""Tests use independently generated element records; no Unity installation needed."""
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from toolkit.adapters import _rewired, cactus, cuphead, streets


def profile(module):
    return json.loads(Path(module.__file__).with_name("mappings.json").read_text())


def elements():
    return {
        "axes": [{"elementIdentifier": i, "keep": i * 7} for i in range(4)],
        "buttons": [{"elementIdentifier": i, "keep": i * 7} for i in range(4, 20)],
    }


class RewiredTests(unittest.TestCase):
    def test_cuphead_configs_convert_to_distinct_face_maps_and_legacy_dpad(self):
        cfg = profile(cuphead)
        for name, south in (("pro3", 2), ("ultimate2", 1)):
            table = elements()
            cuphead.apply_layout(table, cfg["controllers"][name]["unity_fallback"])
            buttons = {v["elementIdentifier"]: v for v in table["buttons"]}
            self.assertEqual(buttons[4]["sourceButton"], south)
            self.assertEqual(buttons[13]["sourceButton"], 12)
            self.assertEqual((buttons[16]["sourceAxis"], buttons[16]["sourceAxisPole"]), (6, 1))
            self.assertEqual((buttons[17]["sourceAxis"], buttons[17]["sourceAxisPole"]), (5, 0))
            self.assertTrue(all(e["keep"] == 7 * e["elementIdentifier"] for e in table["buttons"]))

    def test_new_cuphead_profiles_preserve_donor_and_match_only_the_intended_pad(self):
        cfg = profile(cuphead)
        source = {
            "m_Name": "example donor",
            "osx": {"matchingCriteria": {"disabled": 0}, "variants": ["original"]},
            "fallback_OSX": {"matchingCriteria": {}, "elements": elements(), "variants": ["original"]},
        }
        original = copy.deepcopy(source)
        for key, (_, guid) in cuphead.PROFILES.items():
            controller = cfg["controllers"][key]
            new = cuphead.create_profile(source, controller, guid)
            self.assertEqual(new["controllerGuid"], guid)
            self.assertEqual(new["osx"]["matchingCriteria"]["disabled"], 1)
            self.assertEqual(new["osx"]["variants"], [])
            fallback = new["fallback_OSX"]
            pattern, = fallback["matchingCriteria"]["productName"]
            expected = controller["display_name"]
            for actual in (expected, expected + " " + expected):
                self.assertIsNotNone(re.fullmatch(pattern, actual))
            for actual in ("8BitDo Ultimate 2C Wireless", "8BitDo Pro 30", "8Bitdo NES30 Pro"):
                self.assertIsNone(re.search(pattern, actual))
        self.assertEqual(source, original)
        self.assertEqual(len({guid for _, guid in cuphead.PROFILES.values()}), 2)

    def test_streets_uses_its_own_dpad_and_enables_apple_backend(self):
        cfg = profile(streets)
        table = elements()
        streets.apply_unity_layout(table, cfg["controllers"]["pro3"]["unity_fallback"])
        buttons = {b["elementIdentifier"]: b for b in table["buttons"]}
        self.assertEqual((buttons[16]["sourceAxis"], buttons[17]["sourceAxis"]), (8, 7))
        settings = {"osx_primaryInputSource": 10, "platformVars_osxStandalone": {}, "logLevel": 3}
        streets.patch_input_manager(settings, cfg)
        self.assertEqual(settings["osx_primaryInputSource"], 0)
        self.assertEqual(settings["platformVars_osxStandalone"]["useAppleGameController"], 1)
        self.assertEqual(settings["logLevel"], 3)

    def test_cactus_action_pairs_and_invalid_sources(self):
        cfg = profile(cactus)
        for name, advance in (("pro3", 2), ("ultimate2", 1)):
            values = cactus.load_button_sources(cfg, name)
            self.assertEqual(values[4], advance)
            self.assertEqual((values[8], values[9]), (7, 9))
            self.assertEqual((values[10], values[11]), (8, 10))
        for bad in (True, -1, 128, 7):
            invalid = copy.deepcopy(cfg)
            invalid["controllers"]["pro3"]["actions"]["Fire"] = bad if bad == 7 else [bad, 10]
            with self.assertRaises(ValueError):
                cactus.load_button_sources(invalid, "pro3")

    def test_inventory_preserves_unrelated_objects_and_types(self):
        before = {1188: ("profile", "nes30"), 1208: ("profile", "elecom"), 1185: ("registry", "old")}
        after = {**before, 1185: ("registry", "new"), 1745: ("profile", "pro3")}
        _rewired.verify_inventory(before, after, {1185}, {1745})
        for invalid in (
            {**after, 1208: ("profile", "ultimate2")},
            {**after, 1185: ("different type", "new")},
            {**after, 2000: ("extra", "new")},
            {k: v for k, v in after.items() if k != 1188},
        ):
            with self.assertRaises(ValueError):
                _rewired.verify_inventory(before, invalid, {1185}, {1745})

    def test_metadata_fingerprint_detects_changed_added_or_linked_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            managed = data / "Managed"
            managed.mkdir()
            source = managed / "Research.dll"
            source.write_bytes(b"first")
            external = data / "globalgamemanagers.assets"
            external.write_bytes(b"synthetic metadata")
            expected = _rewired.metadata_fingerprint(data)
            source.write_bytes(b"other")
            self.assertNotEqual(_rewired.metadata_fingerprint(data), expected)
            source.write_bytes(b"first")
            extra = managed / "Extra.dll"
            extra.write_bytes(b"extra")
            self.assertNotEqual(_rewired.metadata_fingerprint(data), expected)
            extra.unlink()
            extra.symlink_to(external)
            with self.assertRaises(ValueError):
                _rewired.metadata_fingerprint(data)

    def test_builder_refuses_game_directory_as_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for stage in (root, root / "out", root.parent):
                with self.assertRaises(ValueError):
                    _rewired.require_stage(root, stage)


if __name__ == "__main__":
    unittest.main()
