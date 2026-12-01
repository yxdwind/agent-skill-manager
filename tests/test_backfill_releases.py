"""Tests for the release-copy backfiller (``scripts/backfill_releases.py``).

The parser must keep the pre-generated copy intact (tag, title, body) and
the dry-run must never touch the network.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "backfill_releases", REPO / "scripts" / "backfill_releases.py")
bf = importlib.util.module_from_spec(SPEC)
# dataclasses resolves annotations through sys.modules, so register first.
sys.modules["backfill_releases"] = bf
SPEC.loader.exec_module(bf)

EXPECTED_TAGS = [
    "v0.26.2", "v0.26.1", "v0.25.0", "v0.24.0",
    "v0.23.0", "v0.22.0", "v0.21.0", "v0.20.1",
]


def test_parse_notes_real_file_covers_all_missing_tags():
    releases = bf.parse_notes(bf.NOTES_FILE.read_text(encoding="utf-8"))
    assert [r.tag for r in releases] == EXPECTED_TAGS
    for release in releases:
        assert release.title.startswith(release.tag)
        assert release.body.strip()
        assert "```" not in release.body


def test_parse_notes_missing_title_raises():
    text = "## Tag: v1.2.3\n\n```\nbody\n```\n"
    with pytest.raises(ValueError, match="no \\*\\*Title:\\*\\*"):
        bf.parse_notes(text)


def test_parse_notes_missing_body_raises():
    text = "## Tag: v1.2.3\n\n**Title:** v1.2.3 — nothing\n"
    with pytest.raises(ValueError, match="no fenced body"):
        bf.parse_notes(text)


def test_parse_notes_ignores_prose_sections():
    text = (
        "# intro prose without a tag\n\n---\n\n"
        "## Tag: v0.0.1\n\n**Title:** v0.0.1 — first\n\n```\nbody one\n```\n\n---\n\n"
        "more prose\n"
    )
    releases = bf.parse_notes(text)
    assert [r.tag for r in releases] == ["v0.0.1"]


def test_dry_run_never_calls_gh(tmp_path, monkeypatch, capsys):
    original = bf.NOTES_FILE
    monkeypatch.setattr(bf, "NOTES_FILE", tmp_path / "missing.md")
    assert bf.backfill(apply=False) == 1  # missing file, no gh call yet
    monkeypatch.setattr(bf, "NOTES_FILE", original)

    def _explode(*_args, **_kwargs):
        raise AssertionError("dry-run must not call gh")

    monkeypatch.setattr(bf, "gh", _explode)
    assert bf.backfill(apply=False) == 0
    out = capsys.readouterr().out
    assert "[dry-run] v0.26.2" in out
