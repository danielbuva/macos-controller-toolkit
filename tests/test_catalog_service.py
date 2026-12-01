import copy
import hashlib
import json
from pathlib import Path

import pytest

from toolkit import cli, demo, discovery, registry, service, transaction


@pytest.fixture
def installation(tmp_path, monkeypatch):
    game = tmp_path / "steamapps/common/Example"
    game.mkdir(parents=True)
    (game / "input").write_bytes(b"original")
    path = game.parent.parent / "appmanifest_17.acf"
    path.write_text('"AppState" { "appid" "17" "installdir" "Example" "buildid" "901" "StateFlags" "4" }')
    entry = {"id": "example", "title": "Example", "steam_appid": "17", "install_dir": "Example", "build_id": "901",
             "version": "Example 1", "framework": "generated", "scope": ["One mapping"], "limitations": [],
             "availability": "available", "originals": {"input": hashlib.sha256(b"original").hexdigest()},
             "outputs": {"input": hashlib.sha256(b"corrected").hexdigest()}}
    monkeypatch.setattr(registry, "catalog", lambda: {"example": entry})
    monkeypatch.setattr(discovery, "state_directory", lambda root, appid: tmp_path / "state")
    return game, path, entry


def test_manifest_identity(installation):
    root, path, entry = installation
    assert service.status(entry, root)["state"] == "original"
    for wrong in ['"StateFlags" "6"', '"StateFlags" "4" "targetbuildid" "999"', '"buildid" "902"', '"appid" "0"']:
        original = path.read_text()
        word = wrong.split()[0]
        tokens = original.split()
        i = tokens.index(word)
        tokens[i:i+2] = [wrong]
        path.write_text(" ".join(tokens))
        assert service.status(entry, root)["state"] == "unsupported"
        with pytest.raises(ValueError):
            service.command("apply", entry, root)
        assert (root / "input").read_bytes() == b"original"
        path.write_text(original)


def test_report_withholds_paths_and_controller_names(installation, monkeypatch):
    root, _, entry = installation
    monkeypatch.setattr(discovery, "controllers", lambda: [dict(model="Sensitive", serial="990", transport="Bluetooth",
                                                                vendor_id="2DC8", product_id="6009")])
    report = service.report(entry, root)
    assert report["state"] == "original"
    assert str(root) not in json.dumps(report) and "Sensitive" not in json.dumps(report)
    assert set(report["controllers"][0]) == {"vendor_id", "product_id", "transport"}


def test_plan_runs_builder_and_rejects_drift_without_changes(installation, monkeypatch):
    root, _, entry = installation

    def build(entry, root, stage):
        (stage / "input").write_bytes(b"corrected")

    monkeypatch.setattr(service, "stage_files", build)
    assert service.command("plan", entry, root)["state"] == "original"
    entry["outputs"]["input"] = "f" * 64
    with pytest.raises((ValueError, transaction.TransactionError)):
        service.command("plan", entry, root)
    assert (root / "input").read_bytes() == b"original"
    assert not (root.parents[2] / "state").exists()


def test_cli_status_and_verify_exit_codes(installation, capsys):
    root, _, entry = installation
    args = ["example", "--root", str(root), "--json"]
    assert cli.main(["status", *args]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "original"
    assert cli.main(["verify", *args]) == 1
    capsys.readouterr()
    (root / "input").write_bytes(b"corrected")
    assert cli.main(["verify", *args]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "patched"


def test_refused_catalog_entry(installation):
    root, _, entry = installation
    entry.update(availability="research", originals={}, outputs={})
    assert service.status(entry, root)["state"] == "unsupported"
    for action in ["plan", "apply", "restore", "recover"]:
        with pytest.raises(ValueError):
            service.command(action, entry, root)


def test_unknown_hardware_and_alternate_transport():
    raw = {"PrimaryUsagePage": 1, "PrimaryUsage": 5, "VendorID": 0x2DC8, "ProductID": 0x6009,
           "Transport": "Bluetooth"}
    devices = discovery.hid_devices([raw, {**raw, "Transport": "USB"}, {**raw, "ProductID": 7},
                                     {**raw, "PrimaryUsage": 6}, {**raw, "Transport": "Bluetooth Low Energy"},
                                     {**raw, "GCSyntheticDevice": True}])
    assert [d["recognized"] for d in devices] == [True, False, False, True]


def test_steam_libraries_dedup_and_bad_input(tmp_path):
    folder = tmp_path / "steamapps"
    folder.mkdir()
    config = folder / "libraryfolders.vdf"
    config.write_text(f'"libraryfolders" {{ "0" {{ "path" "{tmp_path}" }} "1" {{ "path" "/Volumes/Library" }} }}')
    assert discovery.libraries(tmp_path) == [tmp_path.resolve(), Path("/Volumes/Library")]
    for value in ('"x" { "xx" "abc"', '"x" {} "X" {}', '"x" {$}', '"x"', '}'):
        config.write_text(value)
        with pytest.raises(ValueError):
            discovery.keyvalues(config)


def test_catalog_integrity(installation):
    _, _, entry = installation
    registry.validate(entry)
    for field, bad in [("build_id", ""), ("install_dir", "../game"), ("originals", {"../file": "4"*64}),
                       ("outputs", {"input": "a"}), ("id", "some.module"), ("scope", "description")]:
        invalid = copy.deepcopy(entry)
        invalid[field] = bad
        with pytest.raises(ValueError):
            registry.validate(invalid)


def test_release_registry():
    catalog = registry.catalog()
    assert {"hacktag", "cuphead", "cactus", "streets", "cult"} == catalog.keys()
    for e in catalog.values():
        assert len(e["controllers"]) == 2
        if e["availability"] == "available":
            assert e["outputs"] != e["originals"]


def test_demo_real_round_trip():
    result = demo.run()
    assert [s["state"] for s in result["steps"]] == ["original", "patched", "patched", "original", "modified"]

def test_historical_output_is_identified_and_writes_are_blocked(installation):
    root, _, entry = installation
    (root / "input").write_bytes(b"legacy")
    entry["legacy_outputs"] = {"input": hashlib.sha256(b"legacy").hexdigest()}
    assert service.status(entry, root)["legacy_patch"] is True
    with pytest.raises(ValueError):
        service.command("plan", entry, root)
    assert (root / "input").read_bytes() == b"legacy"
