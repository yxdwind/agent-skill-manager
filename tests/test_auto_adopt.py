"""Tests for opt-in product-side auto-adoption (v0.27, P1-Q1..Q15)."""

import json
from unittest.mock import patch

import pytest

import agent_skill_manager.config.products as products_mod
import agent_skill_manager.services.auto_adopt as aamod
import agent_skill_manager.services.watch as watch_mod
from agent_skill_manager.controllers import cli
from agent_skill_manager.services.auto_adopt import (
    adopt_one,
    load_audit,
    scan_candidates,
    undo,
    undo_plan,
)


def _product(tmp_path, short="proda", method="symlink", extra=None):
    pdir = tmp_path / short
    pdir.mkdir()
    spec = {
        "name": short.title(), "short": short, "sync_method": method,
        "macos_path": str(pdir), "windows_path": str(pdir), "linux_path": str(pdir),
        "extra_dirs_macos": [], "extra_dirs_windows": [], "extra_dirs_linux": [],
    }
    if extra:
        # every platform key, otherwise the Linux CI job scans nothing
        spec["extra_dirs_windows"] = [str(extra)]
        spec["extra_dirs_macos"] = [str(extra)]
        spec["extra_dirs_linux"] = [str(extra)]
    return spec, pdir


def _skill(directory, name):
    skill = directory / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: d\n---\nbody", encoding="utf-8",
    )
    return skill


def _central(tmp_path):
    base = tmp_path / "central"
    base.mkdir(exist_ok=True)
    return base


def test_new_real_directory_is_a_candidate(tmp_path):
    spec, pdir = _product(tmp_path)
    _skill(pdir, "alpha")
    found = scan_candidates(central=_central(tmp_path), products=[spec])
    assert [c["name"] for c in found["candidates"]] == ["alpha"]
    assert found["candidates"][0]["product_short"] == "proda"
    assert found["candidates"][0]["content_hash"]


def test_links_and_central_namesakes_are_skipped(tmp_path):
    spec, pdir = _product(tmp_path)
    _skill(pdir, "alpha")
    with patch.object(aamod, "is_symlink_or_junction", return_value=True):
        found = scan_candidates(central=_central(tmp_path), products=[spec])
    assert found["candidates"] == []
    assert found["skipped"][0]["reason"] == "link"

    central = _central(tmp_path)
    _skill(central, "alpha")
    found = scan_candidates(central=central, products=[spec])
    assert found["candidates"] == []
    assert any(s["reason"] == "already-central" for s in found["skipped"])


def test_native_and_pack_products_are_not_scanned(tmp_path):
    for method in ("native", "pack"):
        spec, pdir = _product(tmp_path, short="p-" + method, method=method)
        _skill(pdir, "alpha")
        found = scan_candidates(central=_central(tmp_path), products=[spec])
        assert found["candidates"] == []


def test_extra_dirs_are_covered(tmp_path):
    extra = tmp_path / "extra"
    extra.mkdir()
    spec, _ = _product(tmp_path, extra=extra)
    _skill(extra, "from-extra")
    found = scan_candidates(central=_central(tmp_path), products=[spec])
    assert [c["name"] for c in found["candidates"]] == ["from-extra"]


@pytest.mark.parametrize("platform_key", ["windows", "macos", "linux"])
def test_extra_dirs_are_covered_on_every_platform(tmp_path, monkeypatch, platform_key):
    """The extra-dir keys are per platform.

    A fixture that only sets the Windows and macOS keys scans nothing on the
    Linux CI runner - the local machine never noticed. Pin all three keys so
    the platform gap cannot come back unnoticed.
    """
    monkeypatch.setattr(products_mod, "_platform_key", lambda: platform_key)
    extra = tmp_path / "extra"
    extra.mkdir()
    spec, _ = _product(tmp_path, extra=extra)
    _skill(extra, "from-extra")
    found = scan_candidates(central=_central(tmp_path), products=[spec])
    assert [c["name"] for c in found["candidates"]] == ["from-extra"]


def test_multiple_copies_only_first_is_adopted(tmp_path):
    first, p1 = _product(tmp_path, "aaa")
    second, p2 = _product(tmp_path, "bbb")
    _skill(p1, "alpha")
    _skill(p2, "alpha")
    found = scan_candidates(central=_central(tmp_path), products=[first, second])
    assert len(found["candidates"]) == 1
    assert found["candidates"][0]["product_short"] == "aaa"
    assert [s["reason"] for s in found["skipped"]] == ["duplicate"]


def test_adopt_one_writes_ledger_and_copies_content(tmp_path):
    spec, pdir = _product(tmp_path)
    _skill(pdir, "alpha")
    central = _central(tmp_path)
    found = scan_candidates(central=central, products=[spec])
    result = adopt_one(found["candidates"][0], central=central, verbose=False)
    assert result["status"] == "adopted"
    assert (central / "alpha" / "SKILL.md").exists()
    entry = load_audit(central)["entries"]["alpha"]
    assert entry["product_short"] == "proda"
    assert entry["content_hash"]
    assert entry["adopted_at"].endswith("Z") or "+" in entry["adopted_at"]


def test_undo_keeps_source_real_directory(tmp_path):
    spec, pdir = _product(tmp_path)
    source = _skill(pdir, "alpha")
    central = _central(tmp_path)
    candidate = scan_candidates(central=central, products=[spec])["candidates"][0]
    adopt_one(candidate, central=central, verbose=False)

    plan = undo_plan("alpha", central=central, products=[spec])
    assert plan is not None
    assert plan["source_path"] == str(source)
    assert plan["product_links"] == []  # no links were created in this fixture

    result = undo("alpha", central=central, verbose=False)
    assert result["ok"] is True
    assert result["source_kept"] is True
    assert not (central / "alpha").exists()
    assert source.exists()
    assert "alpha" not in load_audit(central)["entries"]
    assert undo("alpha", central=central, verbose=False)["ok"] is False


def test_watch_default_off_has_no_auto_adopt_side_effects(tmp_path, monkeypatch):
    class FakeBackend:
        def describe(self):
            return "fake"

        def wait(self, timeout):
            raise KeyboardInterrupt()

        def close(self):
            pass

    monkeypatch.setattr(watch_mod, "create_watcher", lambda root, poll_interval=3: FakeBackend())
    with patch.object(watch_mod, "_run_auto_adopt") as run:
        watch_mod.watch_loop(interval=1)
    run.assert_not_called()


def test_watch_auto_adopt_runs_initial_sweep(tmp_path, monkeypatch):
    class FakeBackend:
        def describe(self):
            return "fake"

        def wait(self, timeout):
            raise KeyboardInterrupt()

        def close(self):
            pass

    monkeypatch.setattr(watch_mod, "create_watcher", lambda root, poll_interval=3: FakeBackend())
    with patch.object(watch_mod, "_run_auto_adopt") as run:
        watch_mod.watch_loop(interval=1, auto_adopt=True)
    assert run.call_count >= 1  # Q10 initial full sweep


def test_two_second_budget_leaves_remainder_for_next_iteration():
    candidate = {"name": "alpha", "product_short": "proda", "source_path": "/x"}
    found = {"candidates": [candidate, candidate], "skipped": []}
    with patch.object(watch_mod, "scan_candidates", return_value=found), \
         patch.object(watch_mod, "TIME_BUDGET_S", -1), \
         patch.object(watch_mod, "adopt_one", return_value={"status": "adopted"}) as adopt:
        result = watch_mod._run_auto_adopt(verbose=False)
    assert result["adopted"] == []
    adopt.assert_not_called()


def test_auto_adopt_json_event_shape(capsys):
    candidate = {"name": "alpha", "product_short": "proda", "source_path": "/x"}
    found = {"candidates": [candidate], "skipped": []}
    with patch.object(watch_mod, "scan_candidates", return_value=found), \
         patch.object(watch_mod, "adopt_one", return_value={"status": "adopted"}):
        watch_mod._run_auto_adopt(json_events=True)
    event = json.loads(capsys.readouterr().out)
    assert event["event"] == "auto-adopt"
    assert event["adopted"] == ["alpha"]
    assert event["pending"] == 0


def test_cli_undo_json_is_a_dry_run(tmp_path, capsys, monkeypatch):
    spec, pdir = _product(tmp_path)
    _skill(pdir, "alpha")
    central = _central(tmp_path)
    candidate = scan_candidates(central=central, products=[spec])["candidates"][0]
    adopt_one(candidate, central=central, verbose=False)
    monkeypatch.setattr(aamod, "CENTRAL_DIR", central)

    cli._print_adopt(None, undo="alpha", quiet=True, json_mode=True)
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["dry_run"] is True
    assert data["plan"]["name"] == "alpha"
    assert (central / "alpha").exists()  # dry-run changed nothing


def _prepared_undo(tmp_path, monkeypatch):
    spec, pdir = _product(tmp_path)
    source = _skill(pdir, "alpha")
    central = _central(tmp_path)
    candidate = scan_candidates(central=central, products=[spec])["candidates"][0]
    adopt_one(candidate, central=central, verbose=False)
    monkeypatch.setattr(aamod, "CENTRAL_DIR", central)
    return central, source


def test_cli_undo_declined_keeps_everything(tmp_path, capsys, monkeypatch):
    """Q12: the central copy may only disappear after an explicit 'y'."""
    central, source = _prepared_undo(tmp_path, monkeypatch)
    monkeypatch.setattr("builtins.input", lambda _prompt: "n")
    rc = cli._print_adopt(None, undo="alpha", quiet=True)
    assert rc == 1
    assert (central / "alpha").exists()
    assert source.exists()
    assert "alpha" in load_audit(central)["entries"]
    assert "Cancelled" in capsys.readouterr().out


def test_cli_undo_confirmed_removes_central_but_keeps_source(tmp_path, monkeypatch):
    central, source = _prepared_undo(tmp_path, monkeypatch)
    monkeypatch.setattr("builtins.input", lambda _prompt: "y")
    rc = cli._print_adopt(None, undo="alpha", quiet=True)
    assert rc == 0
    assert not (central / "alpha").exists()
    assert source.exists()  # the product-side real directory survives
    assert "alpha" not in load_audit(central)["entries"]


def test_watch_auto_adopt_creates_a_missing_central_repo(tmp_path, monkeypatch):
    """The feature exists to populate the central repo, so it may create it."""
    missing = tmp_path / "no-central-yet"

    class FakeBackend:
        def describe(self):
            return "fake"

        def wait(self, timeout):
            raise KeyboardInterrupt()

        def close(self):
            pass

    monkeypatch.setattr(watch_mod, "CENTRAL_DIR", missing)
    monkeypatch.setattr(watch_mod, "create_watcher", lambda root, poll_interval=3: FakeBackend())
    with patch.object(watch_mod, "_run_auto_adopt") as run:
        watch_mod.watch_loop(interval=1, auto_adopt=True)
    assert missing.exists()
    assert run.call_count >= 1


def test_watch_without_auto_adopt_still_refuses_a_missing_central_repo(tmp_path, monkeypatch, capsys):
    missing = tmp_path / "still-missing"

    class FakeBackend:
        def describe(self):
            return "fake"

        def wait(self, timeout):
            raise KeyboardInterrupt()

        def close(self):
            pass

    monkeypatch.setattr(watch_mod, "CENTRAL_DIR", missing)
    monkeypatch.setattr(watch_mod, "create_watcher", lambda root, poll_interval=3: FakeBackend())
    with patch.object(watch_mod, "_run_auto_adopt") as run:
        watch_mod.watch_loop(interval=1)
    assert not missing.exists()
    assert run.call_count == 0
    assert "Central repository not found" in capsys.readouterr().out
