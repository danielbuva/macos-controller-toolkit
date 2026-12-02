import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from toolkit import runtime


@pytest.fixture
def runtime_home(tmp_path, monkeypatch):
    interpreter = SimpleNamespace(platform="darwin", version_info=(3, 14),
                                  executable=sys.executable, implementation=sys.implementation)
    monkeypatch.setattr(runtime, "sys", interpreter)
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def test_failed_setup_can_retry_and_only_exposes_verified_environment(runtime_home, monkeypatch):
    calls = []

    def command(args, message):
        calls.append(args)
        if args[3:4] == ["venv"]:
            Path(args[-1]).joinpath("bin").mkdir(exist_ok=True)
        if "--require-hashes" in args and len(calls) == 2:
            raise RuntimeError(message)

    monkeypatch.setattr(runtime, "run", command)
    with pytest.raises(RuntimeError, match="pinned patch dependencies"):
        runtime.install()
    assert not list(runtime_home.rglob("ready"))

    assert runtime.install()["state"] == "ready"
    assert len(list(runtime_home.rglob("ready"))) == 1
    assert calls[-1][-1] == runtime.IMPORT_CHECK
    assert "--only-binary=:all:" in calls[-3]


def test_unknown_interpreter_is_rejected_before_creating_state(runtime_home, monkeypatch):
    monkeypatch.setattr(runtime.sys, "version_info", (3, 10))
    with pytest.raises(ValueError, match="3.11 through 3.14"):
        runtime.install()
    assert not list(runtime_home.iterdir())
