"""Tests for ``skillshuttle uninstall`` (added after v1.0.2).

The command removes the links skillshuttle created in the product
directories.  Two rules carry the whole test suite:

* only links whose target provably points into the central repository are
  removed - real directories and links pointing elsewhere are kept;
* the central repository is never touched - it holds the user's own skills.
"""

import json
import platform
import subprocess
from pathlib import Path

import pytest
from agent_skill_manager.controllers.cli import main
from agent_skill_manager.services import uninstall as un

# --------------------------------------------------------------- fixtures

def _make_link(link: Path, target: Path) -> None:
    """Create a link the way the product dirs hold them.

    Windows uses a junction (``mklink /J`` - no admin rights needed, and
    ``os.readlink`` reads it back), everywhere else a symlink.
    """
    if platform.system() == "Windows":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        link.symlink_to(target, target_is_directory=True)


def _skill(root: Path, name: str) -> Path:
    """A central-repo skill directory (a directory carrying SKILL.md)."""
    path = root / name
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: test skill\n---\n", encoding="utf-8"
    )
    return path


def _product(short: str, directory: Path, settings_file: Path | None = None) -> dict:
    """A product spec pointing at *directory* on every platform."""
    spec = {
        "name": short,
        "short": short,
        "macos_path": directory,
        "windows_path": directory,
        "linux_path": directory,
        "sync_method": "symlink",
        "note": "test product",
        "extra_dirs_macos": [],
        "extra_dirs_windows": [],
        "extra_dirs_linux": [],
    }
    if settings_file is not None:
        spec["settings_file"] = settings_file
        spec["settings_mode"] = "skills-switch"
    return spec


@pytest.fixture
def world(tmp_path):
    """A miniature machine: central repo + one product directory."""
    central = tmp_path / "central"
    central.mkdir()
    product_dir = tmp_path / "product"
    product_dir.mkdir()
    settings = tmp_path / "settings.json"

    alpha = _skill(central, "alpha")
    _make_link(product_dir / "alpha", alpha)          # managed link
    _make_link(product_dir / "gamma", tmp_path / "elsewhere")
    (tmp_path / "elsewhere").mkdir()
    beta = product_dir / "beta"
    beta.mkdir()
    (beta / "SKILL.md").write_text("---\nname: beta\n---\n", encoding="utf-8")

    spec = _product("fakeprod", product_dir, settings)
    return {
        "central": central,
        "product_dir": product_dir,
        "settings": settings,
        "products": [spec],
        "spec": spec,
    }


# --------------------------------------------------------------- the plan

def test_plan_finds_the_managed_link(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    assert [item["skill"] for item in plan["links"]] == ["alpha"]
    assert plan["links"][0]["product"] == "fakeprod"


def test_plan_keeps_real_directories(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    kept = {item["skill"]: item["reason"] for item in plan["kept"]}
    assert kept["beta"] == un.REASON_REAL_DIR


def test_plan_keeps_links_pointing_outside_the_central_repo(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    kept = {item["skill"]: item["reason"] for item in plan["kept"]}
    assert kept["gamma"] == un.REASON_EXTERNAL_LINK


def test_plan_skips_the_native_and_pack_products(world):
    """MiniMax Code's dir IS the central repo; DuMate has no directory."""
    native = _product("nativeprod", world["central"])
    native["sync_method"] = "native"
    pack = _product("packprod", world["product_dir"])
    pack["sync_method"] = "pack"
    plan = un.build_plan(
        central=world["central"], products=[native, pack, world["spec"]]
    )
    assert [item["product"] for item in plan["links"]] == ["fakeprod"]


def test_plan_never_lists_the_central_repository_as_a_product(world):
    """A native product pointing at the central dir must not report its
    own skills as 'kept real directories'."""
    native = _product("nativeprod", world["central"])
    native["sync_method"] = "native"
    plan = un.build_plan(central=world["central"], products=[native])
    assert plan["links"] == []
    assert plan["kept"] == []


def test_plan_counts_the_central_skills(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    assert plan["central"]["skills"] == 1
    assert plan["central"]["kept"] is True


def test_dead_link_into_the_central_repo_is_still_managed(world):
    """A junction whose target is gone is still skillshuttle's leftover."""
    dead = world["central"] / "deleted-skill"
    _make_link(world["product_dir"] / "deleted-skill", dead)
    plan = un.build_plan(central=world["central"], products=world["products"])
    assert "deleted-skill" in [item["skill"] for item in plan["links"]]


# -------------------------------------------------------------- the apply

def test_apply_removes_only_the_managed_link(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    result = un.apply_plan(plan, verbose=False)
    assert [item["skill"] for item in result["removed"]] == ["alpha"]
    assert not (world["product_dir"] / "alpha").exists()
    assert (world["product_dir"] / "beta").exists()      # real dir kept
    assert (world["product_dir"] / "gamma").exists()     # external link kept


def test_apply_never_touches_the_central_repository(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    un.apply_plan(plan, verbose=False)
    assert (world["central"] / "alpha" / "SKILL.md").exists()


def test_apply_is_idempotent(world):
    plan = un.build_plan(central=world["central"], products=world["products"])
    un.apply_plan(plan, verbose=False)
    second = un.build_plan(central=world["central"], products=world["products"])
    assert second["links"] == []
    result = un.apply_plan(second, verbose=False)
    assert result["removed"] == []


def test_apply_disables_the_product_settings_switch(world):
    world["settings"].write_text(
        json.dumps({"skills": {"alpha": {"enabled": True}}}), encoding="utf-8"
    )
    plan = un.build_plan(central=world["central"], products=world["products"])
    # ``get_product_by_short`` reads the real registry; point it at the fake.
    original = un.get_product_by_short
    un.get_product_by_short = lambda short: world["spec"] if short == "fakeprod" else None
    try:
        result = un.apply_plan(plan, verbose=False)
    finally:
        un.get_product_by_short = original
    assert result["settings"] == [{"product": "fakeprod", "skill": "alpha"}]
    settings = json.loads(world["settings"].read_text(encoding="utf-8"))
    assert "alpha" not in settings.get("skills", {})


# ------------------------------------------------------------ distribution

def test_uninstall_command_for_a_pip_install():
    info = {"name": "skillshuttle", "version": "1.0.2", "mode": "pip"}
    assert un.uninstall_command(info) == "pip uninstall skillshuttle"


def test_uninstall_command_for_the_legacy_distribution():
    info = {"name": "cn-skill-sync", "version": "0.31.0", "mode": "pip"}
    assert un.uninstall_command(info) == "pip uninstall cn-skill-sync"


def test_uninstall_command_for_a_uv_tool_install():
    info = {"name": "skillshuttle", "version": "1.0.2", "mode": "no-pip"}
    assert un.uninstall_command(info) == "uv tool uninstall skillshuttle"


def test_uninstall_command_for_an_editable_install():
    info = {"name": "skillshuttle", "version": "1.0.2", "mode": "editable"}
    assert un.uninstall_command(info) == ""


# --------------------------------------------------------------- the CLI

def _patch_world(monkeypatch, world):
    """Point the uninstall service at the miniature machine."""
    monkeypatch.setattr(un, "CENTRAL_DIR", world["central"])
    monkeypatch.setattr(un, "PRODUCTS", world["products"])
    monkeypatch.setattr(
        un, "get_product_by_short",
        lambda short: world["spec"] if short == "fakeprod" else None,
    )
    monkeypatch.setattr(
        "agent_skill_manager.services.welcome.maybe_print_welcome",
        lambda **kwargs: False,
    )


def test_cli_dry_run_changes_nothing(world, monkeypatch, capsys):
    _patch_world(monkeypatch, world)
    main(["uninstall", "--dry-run"])
    out = capsys.readouterr().out
    assert "Uninstall plan" in out
    assert (world["product_dir"] / "alpha").exists()


def test_cli_json_prints_the_plan_and_changes_nothing(world, monkeypatch, capsys):
    _patch_world(monkeypatch, world)
    main(["uninstall", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["links"][0]["skill"] == "alpha"
    assert payload["removed"] == []
    assert (world["product_dir"] / "alpha").exists()


def test_cli_yes_executes(world, monkeypatch, capsys):
    _patch_world(monkeypatch, world)
    main(["uninstall", "--yes"])
    out = capsys.readouterr().out
    assert "Removed 1 link(s)" in out
    assert not (world["product_dir"] / "alpha").exists()
    assert (world["product_dir"] / "beta").exists()


def test_cli_json_with_yes_executes_and_reports(world, monkeypatch, capsys):
    _patch_world(monkeypatch, world)
    main(["uninstall", "--json", "--yes"])
    payload = json.loads(capsys.readouterr().out)
    assert [item["skill"] for item in payload["removed"]] == ["alpha"]
    assert not (world["product_dir"] / "alpha").exists()


def test_cli_cancels_when_the_prompt_is_answered_no(world, monkeypatch, capsys):
    _patch_world(monkeypatch, world)
    monkeypatch.setattr("builtins.input", lambda *args: "n")
    with pytest.raises(SystemExit) as excinfo:
        main(["uninstall"])
    assert excinfo.value.code == 1
    assert "Cancelled" in capsys.readouterr().out
    assert (world["product_dir"] / "alpha").exists()


def test_cli_cancels_on_eof(world, monkeypatch, capsys):
    """No TTY (a pipe) must not execute the uninstall."""
    _patch_world(monkeypatch, world)

    def _eof(*args):
        raise EOFError

    monkeypatch.setattr("builtins.input", _eof)
    with pytest.raises(SystemExit) as excinfo:
        main(["uninstall"])
    assert excinfo.value.code == 1
    assert (world["product_dir"] / "alpha").exists()
