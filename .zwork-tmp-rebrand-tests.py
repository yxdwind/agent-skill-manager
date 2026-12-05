# one-off: rebrand test_upgrade.py stubs + add rename-migration tests
from pathlib import Path

p = Path('tests/test_upgrade.py')
t = p.open('r', encoding='utf-8', newline='').read()


def rep(old: str, new: str, expected: int) -> None:
    global t
    n = t.count(old)
    assert n == expected, f"{old!r}: found {n}, expected {expected}"
    t = t.replace(old, new)


# stub dicts gain the "dist" key (cli.py now reads info["dist"])
rep('{"mode": "pip", "version": "0.28.0"}',
    '{"mode": "pip", "version": "0.28.0", "dist": up.DIST_NAME}', 7)
rep('{"mode": "editable", "version": "0.28.0"}',
    '{"mode": "editable", "version": "0.28.0", "dist": up.DIST_NAME}', 1)
rep('{"mode": "no-pip", "version": "0.28.0"}',
    '{"mode": "no-pip", "version": "0.28.0", "dist": up.DIST_NAME}', 1)
rep('{"mode": "missing", "version": None}',
    '{"mode": "missing", "version": None, "dist": None}', 2)

# single-line updates
rep('"""Tests for ``askill upgrade`` (self-upgrade from PyPI).',
    '"""Tests for ``skillshuttle upgrade`` (self-upgrade from PyPI; ``askill`` alias).', 1)
rep('"--upgrade", "cn-skill-sync",', '"--upgrade", "skillshuttle",', 1)
rep('assert "uv tool upgrade cn-skill-sync" in out',
    'assert "uv tool upgrade skillshuttle" in out', 1)

# legacy-dist helper appended right after _patch_dist
anchor = '    monkeypatch.setattr(importlib.metadata, "distribution", lambda _name: dist)'
helper = (
    anchor + '\r\n'
    + '\r\n'
    + '\r\n'
    + 'def _patch_dist_legacy(monkeypatch, dist):\r\n'
    + '    """Only the legacy ``cn-skill-sync`` distribution is installed."""\r\n'
    + '    def _lookup(name):\r\n'
    + '        if name == up.DIST_NAME:\r\n'
    + '            raise importlib.metadata.PackageNotFoundError\r\n'
    + '        return dist\r\n'
    + '    monkeypatch.setattr(importlib.metadata, "distribution", _lookup)'
)
assert t.count(anchor) == 1, "anchor not unique"
t = t.replace(anchor, helper)

NEW_TESTS = '''

# ------------------------------------------------------- rename (v0.32.0)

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
'''
t = t.rstrip('\n') + '\n' + NEW_TESTS

p.open('w', encoding='utf-8', newline='').write(t)
print('test_upgrade.py updated OK')
