"""``skillshuttle uninstall`` - remove skillshuttle's footprint from this machine.

The CLI cannot reliably uninstall itself: on Windows the running
``skillshuttle.exe`` is locked by the loader, so ``pip uninstall`` fails on
the very file it is trying to delete.  This module therefore does the part
that *is* reliable - dropping the links skillshuttle created in every
product directory - and prints the command that removes the distribution.

Two rules drive the whole module:

* **Only links whose target provably points into the central repository are
  removed.**  Everything else is kept and reported: real directories (a
  skill the user installed by hand, or a copy left behind when a link
  creation fell back to copying) and links that point somewhere else.  A
  link whose target cannot be read at all is kept too - leaving litter
  behind beats deleting somebody's data.
* **The central repository is never touched.**  It holds the user's own
  skills; wiping it is data loss, not an uninstall.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..config.products import (
    CENTRAL_DIR,
    PRODUCTS,
    get_all_product_dirs,
    get_product_by_short,
)
from ..models.product import ProductSpec
from ..utils.filesystem import is_symlink_or_junction, remove_path
from .inventory import list_skills

__all__ = [
    "REASON_EXTERNAL_LINK",
    "REASON_REAL_DIR",
    "REASON_UNREADABLE",
    "apply_plan",
    "build_plan",
    "distribution_info",
    "print_plan",
    "print_result",
    "uninstall_command",
]

REASON_REAL_DIR = "real directory"
REASON_EXTERNAL_LINK = "link outside the central repository"
REASON_UNREADABLE = "unreadable link target"

# Short labels for the human summary - the machine-readable plan keeps the
# full reason strings.
_REASON_LABELS = {
    REASON_REAL_DIR: "real director(ies)",
    REASON_EXTERNAL_LINK: "external link(s)",
    REASON_UNREADABLE: "unreadable link(s)",
}


# ------------------------------------------------------------------ helpers

def _strip_extended_prefix(raw: str) -> str:
    """Turn a Windows extended-length path into a normal one.

    ``os.readlink`` on a junction returns ``\\\\?\\C:\\...``; the prefix
    breaks every comparison with an ordinary path.
    """
    if raw.startswith("\\\\?\\UNC\\"):
        return "\\\\" + raw[len("\\\\?\\UNC\\"):]
    if raw.startswith("\\\\?\\"):
        return raw[len("\\\\?\\"):]
    return raw


def _link_target(path: Path) -> Path | None:
    """The recorded target of a symlink/junction, or ``None`` if unreadable.

    ``os.readlink`` is used instead of ``Path.resolve()`` on purpose: it
    returns the *recorded* target even when that target no longer exists
    (a dead junction), which is exactly the leftover an uninstall has to
    recognise.  ``resolve()`` would silently return the link itself.
    """
    try:
        raw = os.readlink(path)
    except OSError:
        return None
    if not raw:
        return None
    target = Path(_strip_extended_prefix(raw))
    if not target.is_absolute():
        target = path.parent / target
    return target


def _is_inside(target: Path, central: Path) -> bool:
    """Whether *target* lives inside *central* (case-insensitive on Windows)."""
    try:
        t = os.path.normcase(os.path.abspath(str(target)))
        c = os.path.normcase(os.path.abspath(str(central)))
        return os.path.commonpath([t, c]) == c
    except ValueError:
        # Different drives on Windows - definitely not inside.
        return False


def _is_skill_dir(path: Path) -> bool:
    """Whether a real directory looks like a skill (it carries SKILL.md)."""
    try:
        return (path / "SKILL.md").exists()
    except OSError:
        return False


def _product_dirs(product: ProductSpec) -> list[Path]:
    """The product's skill directories, primary first, without duplicates."""
    dirs: list[Path] = []
    for directory in get_all_product_dirs(product):
        if directory not in dirs:
            dirs.append(directory)
    return dirs


# ------------------------------------------------------------ distribution

def distribution_info() -> dict:
    """How the running skillshuttle was installed (name / version / mode)."""
    from . import upgrade as up

    try:
        info = up.detect_install_mode()
    except Exception:
        return {"name": None, "version": None, "mode": "unknown"}
    return {
        "name": info.get("dist"),
        "version": info.get("version"),
        "mode": info.get("mode"),
    }


def uninstall_command(info: dict) -> str:
    """The command that removes the distribution itself (may be empty).

    Empty means "there is nothing sensible to run": an editable install is
    a source checkout (delete the directory), and a missing distribution
    has nothing to uninstall.
    """
    dist = info.get("name") or "skillshuttle"
    mode = info.get("mode")
    if mode == "pip":
        return f"pip uninstall {dist}"
    if mode == "no-pip":
        return f"uv tool uninstall {dist}"
    if mode in ("editable", "missing"):
        return ""
    return f"pip uninstall {dist}"


# ------------------------------------------------------------------- plan

def build_plan(central: Path | None = None, products: Any = None) -> dict:
    """Scan every product directory and classify what an uninstall would do.

    Read-only: nothing is removed.  The returned dict is JSON-serialisable
    and is what ``--json`` prints.
    """
    base = Path(central) if central is not None else CENTRAL_DIR
    prods = list(products) if products is not None else list(PRODUCTS)

    links: list[dict] = []
    kept: list[dict] = []

    for product in prods:
        if product.get("sync_method") in ("native", "pack"):
            # MiniMax Code's skill directory *is* the central repository and
            # DuMate has no directory at all - neither one holds links we
            # created.
            continue
        short = product["short"]
        for directory in _product_dirs(product):
            if not directory.is_dir():
                continue
            try:
                entries = sorted(directory.iterdir())
            except OSError:
                continue
            for entry in entries:
                if is_symlink_or_junction(entry):
                    target = _link_target(entry)
                    if target is None:
                        kept.append({
                            "product": short,
                            "path": str(entry),
                            "skill": entry.name,
                            "reason": REASON_UNREADABLE,
                        })
                    elif _is_inside(target, base):
                        links.append({
                            "product": short,
                            "path": str(entry),
                            "skill": entry.name,
                            "target": str(target),
                        })
                    else:
                        kept.append({
                            "product": short,
                            "path": str(entry),
                            "skill": entry.name,
                            "reason": REASON_EXTERNAL_LINK,
                            "target": str(target),
                        })
                elif entry.is_dir() and _is_skill_dir(entry):
                    kept.append({
                        "product": short,
                        "path": str(entry),
                        "skill": entry.name,
                        "reason": REASON_REAL_DIR,
                    })

    info = distribution_info()
    skills = list_skills(base) if base.exists() else []
    return {
        "central": {"path": str(base), "skills": len(skills), "kept": True},
        "distribution": info,
        "uninstall_command": uninstall_command(info),
        "links": links,
        "kept": kept,
        "removed": [],
        "settings": [],
    }


# ------------------------------------------------------------------- apply

def apply_plan(plan: dict, *, verbose: bool = True) -> dict:
    """Execute the plan: remove the managed links, keep everything else.

    Returns a result dict with the same shape as the plan plus ``removed``
    and ``settings`` filled in.
    """
    from .sync.settings_io import _disable_in_settings

    removed: list[dict] = []
    failed: list[dict] = []
    settings: list[dict] = []

    for item in plan.get("links", []):
        path = Path(item["path"])
        try:
            remove_path(path)
        except OSError as exc:
            failed.append({**item, "error": str(exc)})
            if verbose:
                print(f"  {item['product']}: could not remove {path.name} ({exc})")
            continue
        removed.append(item)
        # The skill must also be switched off in the product's settings.json,
        # otherwise the IDE keeps listing a skill whose link is gone.
        product = get_product_by_short(item["product"])
        if (product and product.get("settings_file")
                and product.get("settings_mode") == "skills-switch"
                and _disable_in_settings(Path(product["settings_file"]), item["skill"])):
            settings.append({"product": item["product"], "skill": item["skill"]})

    result = {
        **plan,
        "removed": removed,
        "failed": failed,
        "settings": settings,
    }
    if verbose:
        print_result(result)
    return result


# ----------------------------------------------------------------- printing

def _group_by_product(items: list[dict]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for item in items:
        grouped.setdefault(item["product"], []).append(item["skill"])
    return grouped


def _sample(names: list[str], limit: int = 3) -> str:
    """``a, b, c, ... +12 more`` - a full list is unreadable at 100+ skills."""
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f", ... +{len(names) - limit} more"


def _count_by_reason(items: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        reason = item.get("reason", "kept")
        counts[reason] = counts.get(reason, 0) + 1
    return counts


def print_plan(plan: dict) -> None:
    """Print the human-readable plan.

    A machine with 100+ skills produces thousands of entries, so the human
    view summarises per product and shows a sample; ``--json`` carries the
    complete list.
    """
    links = plan.get("links", [])
    kept = plan.get("kept", [])
    central = plan.get("central", {})

    print("Uninstall plan:")
    if links:
        products = len({item["product"] for item in links})
        print(f"  managed links to remove: {len(links)} link(s) "
              f"across {products} product(s)")
        for product, names in _group_by_product(links).items():
            print(f"    {product}: {len(names)} ({_sample(names)})")
    else:
        print("  managed links to remove: (none)")

    if kept:
        products = len({item["product"] for item in kept})
        print(f"  kept - not managed by skillshuttle: {len(kept)} entry/entries "
              f"across {products} product(s)")
        by_product_reason: dict[str, dict[str, int]] = {}
        for item in kept:
            by_product_reason.setdefault(item["product"], {})
            reason = item.get("reason", "kept")
            by_product_reason[item["product"]][reason] = \
                by_product_reason[item["product"]].get(reason, 0) + 1
        for product, reasons in by_product_reason.items():
            listed = ", ".join(
                f"{count} {_REASON_LABELS.get(reason, reason)}"
                for reason, count in reasons.items()
            )
            print(f"    {product}: {listed}")
    else:
        print("  kept - not managed by skillshuttle: (none)")

    print(f"  central repository: {central.get('path')} "
          f"({central.get('skills')} skill(s), kept)")
    if links or kept:
        print("  run with --json for the complete list")


def print_result(result: dict) -> None:
    """Print the human-readable outcome."""
    removed = result.get("removed", [])
    settings = result.get("settings", [])
    kept = result.get("kept", [])
    central = result.get("central", {})

    print(f"Removed {len(removed)} link(s).")
    if settings:
        print(f"Disabled {len(settings)} skill(s) in product settings.")
    if kept:
        print(f"Kept {len(kept)} entry/entries that skillshuttle does not manage "
              f"(listed in the plan).")
    print(f"Central repository kept: {central.get('path')} "
          f"({central.get('skills')} skill(s)).")

    command = result.get("uninstall_command")
    mode = (result.get("distribution") or {}).get("mode")
    if command:
        print("To remove the CLI itself, run:")
        print(f"  {command}")
    elif mode == "editable":
        print("This is an editable install - the checkout is the code; "
              "delete the directory to remove it.")
