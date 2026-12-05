"""Automatic adoption of product-side skills into the central repo (v0.27).

See ``docs/auto-adopt-design.md`` for the fifteen settled design decisions.
This module is only called from ``skillshuttle watch --auto-adopt``; without the flag
there is no behavioural change at all.

Hard rules encoded here:

* only a **real directory** with ``SKILL.md`` and **no central namesake** is
  adopted - links, conflicts and drift stay in the human ``adopt`` path;
* the source product keeps its real directory forever, including after undo
  (``sync.remove_skill`` deliberately deletes product-side entries and is
  therefore *not* used here);
* provenance goes to ``.askill-adoptions.json``, never to
  ``.askill-sources.json`` (that would make ``update`` assume a git remote).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.products import CENTRAL_DIR, PRODUCTS, get_all_product_dirs
from ..utils.filesystem import is_symlink_or_junction, remove_path
from .inventory import list_skills

__all__ = [
    "AUDIT_FILE",
    "TIME_BUDGET_S",
    "adopt_one",
    "load_audit",
    "save_audit",
    "scan_candidates",
    "undo",
    "undo_plan",
]

AUDIT_FILE = ".askill-adoptions.json"
AUDIT_VERSION = 1
TIME_BUDGET_S = 2.0  # per watch-loop iteration, not per candidate


def _base(central: Path | None) -> Path:
    return Path(central) if central is not None else CENTRAL_DIR


def load_audit(central: Path | None = None) -> dict[str, Any]:
    """Read the adoption ledger; a corrupt file degrades to an empty one."""
    try:
        data = json.loads((_base(central) / AUDIT_FILE).read_text(encoding="utf-8"))
        if data.get("version") == AUDIT_VERSION and isinstance(data.get("entries"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"version": AUDIT_VERSION, "entries": {}}


def save_audit(data: dict[str, Any], central: Path | None = None) -> None:
    """Atomically write the ledger so a crash cannot leave a half record."""
    base = _base(central)
    base.mkdir(parents=True, exist_ok=True)
    target = base / AUDIT_FILE
    tmp = base / (AUDIT_FILE + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    tmp.replace(target)


def _content_hash(skill_dir: Path) -> str:
    try:
        return hashlib.sha256((skill_dir / "SKILL.md").read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


def scan_candidates(
    central: Path | None = None,
    products: Any = None,
) -> dict[str, list[dict[str, Any]]]:
    """Find auto-adoptable skills and explain every rejected directory.

    Returns ``{"candidates": [...], "skipped": [...]}``. ``products`` defaults
    to the module-level ``PRODUCTS`` (the established patch seam).
    """
    base = _base(central)
    sources = products if products is not None else PRODUCTS
    central_names = {d.name for d in list_skills(base)} if base.exists() else set()

    candidates: dict[str, dict[str, Any]] = {}
    skipped: list[dict[str, Any]] = []
    for product in sources:
        if product.get("sync_method") != "symlink":
            continue
        short = product.get("short", "?")
        for directory in get_all_product_dirs(product):
            if not directory or not Path(directory).exists():
                continue
            try:
                entries = sorted(Path(directory).iterdir())
            except OSError:
                skipped.append({
                    "name": None, "product": short,
                    "reason": "unreadable", "path": str(directory),
                })
                continue
            for entry in entries:
                if not entry.is_dir() or not (entry / "SKILL.md").exists():
                    continue
                if is_symlink_or_junction(entry):
                    reason = "link"
                elif entry.name in central_names:
                    reason = "already-central"
                elif entry.name in candidates:
                    reason = "duplicate"
                else:
                    reason = ""
                if reason:
                    skipped.append({
                        "name": entry.name, "product": short,
                        "reason": reason, "path": str(entry),
                    })
                    continue
                candidates[entry.name] = {
                    "name": entry.name,
                    "product_short": short,
                    "source_path": str(entry),
                    "content_hash": _content_hash(entry),
                }
    return {"candidates": list(candidates.values()), "skipped": skipped}


def adopt_one(
    candidate: dict[str, Any],
    central: Path | None = None,
    *,
    audit: bool = True,
    verbose: bool = True,
) -> dict[str, Any]:
    """Copy one candidate into the central repo and record its provenance."""
    name = candidate["name"]
    base = _base(central)
    dest = base / name
    if dest.exists():
        return {"name": name, "status": "skipped", "reason": "already-central"}

    base.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copytree(Path(candidate["source_path"]), dest)
    except OSError as exc:
        return {"name": name, "status": "failed", "reason": str(exc)}

    if audit:
        data = load_audit(base)
        data["entries"][name] = {
            "product_short": candidate.get("product_short", "?"),
            "source_path": candidate.get("source_path", ""),
            "content_hash": candidate.get("content_hash", ""),
            "adopted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        save_audit(data, base)
    if verbose:
        print(f"  [auto-adopt] {name} <- {candidate.get('product_short', '?')}")
    return {"name": name, "status": "adopted", "central_path": str(dest)}


def undo_plan(
    skill_name: str,
    central: Path | None = None,
    products: Any = None,
) -> dict[str, Any] | None:
    """Describe an undo without touching the filesystem."""
    base = _base(central)
    entry = load_audit(base)["entries"].get(skill_name)
    if entry is None:
        return None
    sources = products if products is not None else PRODUCTS
    links: list[str] = []
    for product in sources:
        if product.get("sync_method") in ("native", "pack"):
            continue
        for directory in get_all_product_dirs(product):
            if not directory:
                continue
            candidate = Path(directory) / skill_name
            # Only links are cleaned. A real directory - including the source
            # product's own copy - is always left untouched.
            if candidate.exists() and is_symlink_or_junction(candidate):
                links.append(str(candidate))
    return {
        "name": skill_name,
        "central_path": str(base / skill_name),
        "source_path": entry.get("source_path", ""),
        "product_short": entry.get("product_short", "?"),
        "product_links": links,
    }


def undo(
    skill_name: str,
    central: Path | None = None,
    *,
    dry_run: bool = False,
    verbose: bool = True,
) -> dict[str, Any]:
    """Undo an auto-adoption; keep every real directory (Q12)."""
    plan = undo_plan(skill_name, central)
    if plan is None:
        return {"ok": False, "error": f"not an auto-adopted skill: {skill_name}"}
    if dry_run:
        return {"ok": True, "dry_run": True, "plan": plan, "removed": []}

    removed: list[str] = []
    for link in plan["product_links"]:
        try:
            remove_path(Path(link))
            removed.append(link)
        except OSError as exc:
            if verbose:
                print(f"  [undo] could not remove {link}: {exc}")
    central_dir = Path(plan["central_path"])
    if central_dir.exists():
        try:
            shutil.rmtree(central_dir)
            removed.append(str(central_dir))
        except OSError as exc:
            return {"ok": False, "error": str(exc), "removed": removed}

    data = load_audit(central)
    data["entries"].pop(skill_name, None)
    save_audit(data, central)
    if verbose:
        print(f"  [undo] {skill_name} removed from central; source kept at {plan['source_path']}")
    return {"ok": True, "dry_run": False, "removed": removed, "source_kept": True}
