"""Tests for ``skillshuttle upgrade`` (self-upgrade from PyPI; ``skillshuttle`` alias).

Network is never touched: PyPI responses and the install-mode probe are
stubbed; the pip command is built, not run.
"""

import argparse
import importlib.metadata
import importlib.util
import json
import subprocess
import urllib.error

import pytest
from agent_skill_manager.controllers import cli
from agent_skill_manager.services import upgrade as up

# ---------------------------------------------------------------- compare

@pytest.mark.parametrize("latest,current,expected", [
    ("0.28.1", "0.28.0", True),
    ("0.28.0", "0.28.0", False),
    ("0.28.0", "0.28.1", False),
    ("0.29.0", "0.28.9", True),
    ("0.28.10", "0.28.9", True),   # numeric, not lexicographic
    ("1.0.0", "0.99.99", True),
    ("0.27.0", "0.28.0", False),
])
def test_is_newer_table(latest, current, expected):
    assert up.is_newer(latest, current) is expected


def test_parse_version_numeric_segments_beat_strings():
    assert up.parse_version("0.28.10") > up.parse_version("0.28.9")
    assert up.parse_version("0.9.0") < up.parse_version("0.10.0")


# ---------------------------------------------------------------- install mode

class _FakeDist:
    def __init__(self, version="0.28.0", direct_url=None):
        self.version = version
        self._direct_url = direct_url

    def read_text(self, name):
        if name != "direct_url.json" or self._direct_url is None:
            return None
        return json.dumps(self._direct_url)


def _patch_dist(monkeypatch, dist):
    monkeypatch.setattr(importlib.metadata, "distribution", lambda _name: dist)


def _patch_dist_legacy(monkeypatch, dist):
    """Only the legacy ``cn-skill-sync`` distribution is installed."""
    def _lookup(name):
        if name == up.DIST_NAME:
            raise importlib.metadata.PackageNotFoundError
        return dist
    monkeypatch.setattr(importlib.metadata, "distribution", _lookup)


def test_detect_mode_missing(monkeypatch):
    def _raise(_name):
        raise importlib.metadata.PackageNotFoundError
    monkeypatch.setattr(importlib.metadata, "distribution", _raise)
    assert up.detect_install_mode() == {"mode": "missing", "version": None, "dist": None}


def test_detect_mode_editable(monkeypatch):
    _patch_dist(monkeypatch, _FakeDist(direct_url={
        "url": "file:///repo", "dir_info": {"editable": True}}))
    monkeypatch.setattr(up, "_pkg_version", lambda: "0.28.0")
    info = up.detect_install_mode()
    assert info["mode"] == "editable"
    assert info["version"] == "0.28.0"


def test_detect_mode_editable_prefers_pkg_version_over_stale_metadata(monkeypatch):
    """Editable dist metadata is frozen at install time (0.14.0 while the
    source says 0.28.0) - the checkout's __version__ must win."""
    _patch_dist(monkeypatch, _FakeDist(version="0.14.0", direct_url={
        "url": "file:///repo", "dir_info": {"editable": True}}))
    monkeypatch.setattr(up, "_pkg_version", lambda: "0.28.0")
    info = up.detect_install_mode()
    assert info["mode"] == "editable"
    assert info["version"] == "0.28.0"


def test_detect_mode_pip(monkeypatch):
    _patch_dist(monkeypatch, _FakeDist())
    # Environment-independent: the release gate's uv env has no pip module,
    # so the probe must be stubbed instead of trusting the interpreter.
    monkeypatch.setattr(
        importlib.util, "find_spec",
        lambda name: object() if name == "pip" else None)
    info = up.detect_install_mode()
    assert info["mode"] == "pip"


def test_detect_mode_no_pip(monkeypatch):
    _patch_dist(monkeypatch, _FakeDist())
    monkeypatch.setattr(importlib.util, "find_spec", lambda _name: None)
    assert up.detect_install_mode()["mode"] == "no-pip"


# ---------------------------------------------------------------- PyPI fetch

class _FakeResponse:
    def __init__(self, payload):
        self._payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_fetch_latest_version_parses_info(monkeypatch):
    monkeypatch.setattr(
        up.urllib.request, "urlopen",
        lambda _req, timeout: _FakeResponse({"info": {"version": "9.9.9"}}))
    assert up.fetch_latest_version() == "9.9.9"


def test_fetch_latest_version_network_failure_raises(monkeypatch):
    def _boom(_req, timeout):
        raise urllib.error.URLError("connection refused")
    monkeypatch.setattr(up.urllib.request, "urlopen", _boom)
    with pytest.raises(up.UpgradeError, match="PyPI unreachable"):
        up.fetch_latest_version()


def test_fetch_latest_version_bad_payload_raises(monkeypatch):
    monkeypatch.setattr(
        up.urllib.request, "urlopen",
        lambda _req, timeout: _FakeResponse({"info": {}}))
    with pytest.raises(up.UpgradeError, match="no version field"):
        up.fetch_latest_version()


# ---------------------------------------------------------------- pip command

def test_build_pip_command_exact_argv():
    assert up.build_pip_command("/some/python") == [
        "/some/python", "-m", "pip", "install", "--upgrade", "skillshuttle",
    ]


def test_build_pip_command_defaults_to_running_interpreter():
    import sys
    assert up.build_pip_command()[0] == sys.executable


# ---------------------------------------------------------------- CLI wiring

def test_upgrade_is_registered():
    parser = cli._build_parser()
    args = parser.parse_args(["upgrade", "--check"])
    assert args.command == "upgrade"
    assert args.check is True


def _ns(**kwargs):
    defaults = {"quiet": False, "json_mode": False, "check": False}
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


def test_cli_check_reports_update_available(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns(check=True))
    out = capsys.readouterr().out
    assert rc == 0
    assert "0.28.0 -> 9.9.9" in out


def test_cli_check_up_to_date(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.28.0")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns(check=True))
    out = capsys.readouterr().out
    assert rc == 0
    assert "up to date" in out


def test_cli_json_check(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns(check=True, json_mode=True))
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload == {
        "ok": True, "current": "0.28.0", "latest": "9.9.9",
        "upgrade_available": True, "mode": "pip",
        "action": "none", "message": "check only",
    }


def test_cli_refuses_editable(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "editable", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "git pull" in out


def test_cli_no_pip_hints_uv(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "no-pip", "version": "0.28.0", "dist": up.DIST_NAME})
    monkeypatch.setattr(up, "uv_on_path", lambda: True)
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "uv tool upgrade skillshuttle" in out


def test_cli_not_installed(monkeypatch, capsys):
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "missing", "version": None, "dist": None})
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "not installed" in out


def test_cli_pip_upgrade_success(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    monkeypatch.setattr(up, "run_pip_upgrade", lambda: subprocess.CompletedProcess(
        [], 0, stdout="", stderr=""))
    rc = cli._cmd_upgrade(_ns(quiet=True))
    out = capsys.readouterr().out
    assert rc == 0
    assert "upgraded to 9.9.9" in out


def test_cli_pip_upgrade_failure_prints_tail(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "9.9.9")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    monkeypatch.setattr(up, "run_pip_upgrade", lambda: subprocess.CompletedProcess(
        [], 1, stdout="", stderr="ERROR: locked askill.exe"))
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "locked askill.exe" in out
    assert "close other running processes" in out


def test_cli_network_failure_hints_doctor(monkeypatch, capsys):
    def _raise(timeout=8.0):
        raise up.UpgradeError("PyPI unreachable: boom")
    monkeypatch.setattr(up, "fetch_latest_version", _raise)
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "PyPI unreachable" in out
    assert "skillshuttle doctor" in out


def test_cli_silent_when_up_to_date_and_quiet(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.28.0")
    monkeypatch.setattr(up, "detect_install_mode",
                        lambda: {"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME})
    rc = cli._cmd_upgrade(_ns(quiet=True))
    assert rc == 0
    assert capsys.readouterr().out == ""


# ------------------------------------------------------- rename (v1.0.0)

def test_installed_dist_name_prefers_canonical(monkeypatch):
    _patch_dist(monkeypatch, _FakeDist())
    assert up.installed_dist_name() == up.DIST_NAME


def test_installed_dist_name_falls_back_to_legacy(monkeypatch):
    _patch_dist_legacy(monkeypatch, _FakeDist(version="0.31.0"))
    assert up.installed_dist_name() == up.LEGACY_DIST_NAME


def test_detect_mode_reports_legacy_dist(monkeypatch):
    _patch_dist_legacy(monkeypatch, _FakeDist(version="0.31.0"))
    monkeypatch.setattr(
        importlib.util, "find_spec",
        lambda name: object() if name == "pip" else None)
    info = up.detect_install_mode()
    assert info["mode"] == "pip"
    assert info["dist"] == up.LEGACY_DIST_NAME


def test_cli_legacy_install_gets_migration_hint(monkeypatch, capsys):
    """Legacy cn-skill-sync installs must not pip-upgrade in place."""
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.32.0")
    monkeypatch.setattr(up, "detect_install_mode", lambda: {
        "mode": "pip", "version": "0.31.0", "dist": up.LEGACY_DIST_NAME})
    monkeypatch.setattr(up, "run_pip_upgrade", lambda: subprocess.CompletedProcess(
        [], 0, stdout="", stderr=""))  # must never be reached
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "cn-skill-sync was renamed to skillshuttle" in out
    assert "pip uninstall cn-skill-sync" in out


def test_cli_legacy_json_payload_action(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.32.0")
    monkeypatch.setattr(up, "detect_install_mode", lambda: {
        "mode": "pip", "version": "0.31.0", "dist": up.LEGACY_DIST_NAME})
    rc = cli._cmd_upgrade(_ns(json_mode=True))
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["action"] == "rename-migrate"


def test_cli_legacy_check_mentions_rename(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.32.0")
    monkeypatch.setattr(up, "detect_install_mode", lambda: {
        "mode": "pip", "version": "0.31.0", "dist": up.LEGACY_DIST_NAME})
    rc = cli._cmd_upgrade(_ns(check=True))
    out = capsys.readouterr().out
    assert rc == 0
    assert "renamed" in out


def test_cli_legacy_up_to_date_still_reports_clean(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.31.0")
    monkeypatch.setattr(up, "detect_install_mode", lambda: {
        "mode": "pip", "version": "0.31.0", "dist": up.LEGACY_DIST_NAME})
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 0
    assert "up to date" in out


def test_cli_legacy_editable_still_gets_git_pull(monkeypatch, capsys):
    monkeypatch.setattr(up, "fetch_latest_version", lambda timeout=8.0: "0.32.0")
    monkeypatch.setattr(up, "detect_install_mode", lambda: {
        "mode": "editable", "version": "0.31.0", "dist": up.LEGACY_DIST_NAME})
    rc = cli._cmd_upgrade(_ns())
    out = capsys.readouterr().out
    assert rc == 1
    assert "git pull" in out
