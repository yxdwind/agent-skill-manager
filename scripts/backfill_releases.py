#!/usr/bin/env python3
"""Backfill the missing GitHub Release pages from the pre-generated copy.

The release pipeline (release.py) creates a GitHub Release for every new
version, but eight older tags (v0.20.1 - v0.26.2) predate it. Their copy
lives in ``marketing/release-notes-github.md``. This script parses that
file and creates the missing releases with ``gh release create``.

Requires the ``gh`` CLI to be authenticated (``gh auth login`` once).

Usage:
    python scripts/backfill_releases.py            # dry-run: show the plan
    python scripts/backfill_releases.py --apply    # create missing releases
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTES_FILE = REPO_ROOT / "marketing" / "release-notes-github.md"
SLUG = "yxdwind/agent-skill-manager"


@dataclass(frozen=True)
class ReleaseCopy:
    tag: str
    title: str
    body: str


def parse_notes(text: str) -> list[ReleaseCopy]:
    """Parse the ``## Tag: vX`` / ``**Title:** ...`` / fenced-body sections.

    Sections are separated by ``---`` rules; the body is the content of the
    first fenced code block inside the section.
    """
    releases: list[ReleaseCopy] = []
    sections = re.split(r"(?m)^---\s*$", text)
    for section in sections:
        tag_match = re.search(r"(?m)^## Tag: (\S+)\s*$", section)
        if not tag_match:
            continue
        title_match = re.search(r"(?m)^\*\*Title:\*\* (.+?)\s*$", section)
        if not title_match:
            raise ValueError(f"section {tag_match.group(1)} has no **Title:** line")
        body_match = re.search(r"```[a-z]*\n(.*?)```", section, re.DOTALL)
        if not body_match:
            raise ValueError(f"section {tag_match.group(1)} has no fenced body")
        releases.append(
            ReleaseCopy(
                tag=tag_match.group(1),
                title=title_match.group(1),
                body=body_match.group(1).strip(),
            )
        )
    return releases


def gh(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, encoding="utf-8",
        errors="replace",
    )


def gh_authenticated() -> bool:
    return gh("auth", "status").returncode == 0


def release_exists(tag: str) -> bool:
    """True when a GitHub Release for ``tag`` already exists.

    Callers check ``gh_authenticated()`` first, so an auth failure here is
    not a case worth distinguishing from a missing release.
    """
    return gh("release", "view", tag, "--repo", SLUG).returncode == 0


def backfill(apply: bool) -> int:
    if not NOTES_FILE.exists():
        print(f"notes file not found: {NOTES_FILE}", file=sys.stderr)
        return 1
    releases = parse_notes(NOTES_FILE.read_text(encoding="utf-8"))
    print(f"parsed {len(releases)} release sections from {NOTES_FILE.name}")
    if not releases:
        print("nothing to do")
        return 0
    if apply and not gh_authenticated():
        print(
            "gh is not authenticated - run `gh auth login` once, then re-run "
            "with --apply (or paste the pages by hand from the notes file)",
            file=sys.stderr,
        )
        return 1

    created = skipped = 0
    for copy in releases:
        if apply:
            if release_exists(copy.tag):
                print(f"  {copy.tag}: release already exists, skipping")
                skipped += 1
                continue
            with tempfile.NamedTemporaryFile(
                "w", suffix=".md", delete=False, encoding="utf-8", newline="\n",
            ) as handle:
                handle.write(copy.body)
                notes_path = Path(handle.name)
            result = gh(
                "release", "create", copy.tag, "--repo", SLUG,
                "--title", copy.title, "--notes-file", str(notes_path),
                "--verify-tag",
            )
            notes_path.unlink(missing_ok=True)
            if result.returncode != 0:
                print(f"  {copy.tag}: FAILED\n{result.stderr}", file=sys.stderr)
                return 1
            print(f"  {copy.tag}: created - {copy.title}")
            created += 1
        else:
            print(f"  [dry-run] {copy.tag}: {copy.title}")
    if apply:
        print(f"done: {created} created, {skipped} skipped")
    else:
        print("dry-run only - re-run with --apply to create the releases")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true",
        help="actually create the missing releases (default: dry-run)",
    )
    args = parser.parse_args()
    return backfill(apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
