"""Cross-product consistency regression tests (v0.13.0, docs/product-matrix.md).

Locks the guarantees the capability matrix audit promised:

- every product declaration is complete and internally consistent
- sync/status produce an entry for EVERY product, with no silent skips
- shared skill dirs are synced once and reported, not duplicated
- differing real directories are protected from sync (conflict, not clobber)
- per-product frontmatter requirements are surfaced (QwenWork)
- ``adopt all`` works on the verbose path the CLI actually uses (A7 crash)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import patch

from agent_skill_manager.config.products import PRODUCTS
from agent_skill_manager.services import sync as core
from agent_skill_manager.services.spec import product_frontmatter_issues

# declarative facts the docs promise (docs/product-matrix.md §1)
EXPECTED_TOTAL = 14
NO_LINUX = {
    "workbuddy", "trae", "traecn",
    "qodercn", "qwenwork", "doubaowork",
}
# 2026-12-02: TRAE SOLO CN (merged into Trae's unified Agent) and Qoder CN
# IDE (pure alias of Qoder CN) were removed; no shared-dir alias pairs are
# declared today. The invariant test below stays as the placeholder for the
# convention; the dedupe mechanism itself is covered by
# test_shared_dir_synced_once with synthetic products.
SHARED_PAIRS = []
SETTINGS_PRODUCTS = {"workbuddy", "codebuddy"}
QWENWORK_FIELDS = ["name", "version", "description", "description_zh"]


def _short(p):
    return p["short"]


def _by_short(short):
    return next(p for p in PRODUCTS if p["short"] == short)


# ------------------------------------------------------- declarations

class TestDeclarations:
    def test_fifteen_products(self):
        assert len(PRODUCTS) == EXPECTED_TOTAL

    def test_shorts_unique(self):
        shorts = [_short(p) for p in PRODUCTS]
        assert len(shorts) == len(set(shorts))

    def test_symlink_products_have_macos_and_windows(self):
        for p in PRODUCTS:
            if p["sync_method"] == "symlink":
                assert p["macos_path"], f"{p['short']} missing macos_path"
                assert p["windows_path"], f"{p['short']} missing windows_path"

    def test_no_linux_build_set_matches_docs(self):
        none_linux = {_short(p) for p in PRODUCTS if p.get("linux_path") is None}
        # pack-mode DuMate has no paths at all; exclude it from the symlink gap set
        symlink_no_linux = {
            _short(p) for p in PRODUCTS
            if p["sync_method"] == "symlink" and p.get("linux_path") is None
        }
        assert symlink_no_linux == NO_LINUX
        assert "dumate" in none_linux  # pack mode: no paths anywhere

    def test_shared_dir_pairs_declare_same_path(self):
        """A "shared dir" pair is purely a documentation convention; sync_skill
        dedupes via path equality (see synced_dirs in services/sync.py). The
        declaration here is an invariant on paths, not a runtime contract."""
        for primary_short, secondary_short in SHARED_PAIRS:
            pri = _by_short(primary_short)
            sec = _by_short(secondary_short)
            for platform in ("macos", "windows", "linux"):
                assert sec.get(f"{platform}_path") == pri.get(f"{platform}_path"), (
                    f"{secondary_short} and {primary_short} must share {platform}_path"
                )

    def test_settings_mode_on_settings_products(self):
        for p in PRODUCTS:
            if _short(p) in SETTINGS_PRODUCTS:
                assert p.get("settings_file"), f"{p['short']} missing settings_file"
                assert p.get("settings_mode") == "skills-switch"
            else:
                assert not p.get("settings_file"), (
                    f"{p['short']} has settings_file but no declared settings mode"
                )

    def test_required_frontmatter_only_qwenwork(self):
        declaring = {p["short"]: p["required_frontmatter"] for p in PRODUCTS
                     if p.get("required_frontmatter")}
        assert declaring == {"qwenwork": QWENWORK_FIELDS}


# ------------------------------------------------------- sync contract

def _mk_skill(central: Path, name: str = "demo-skill") -> Path:
    d = central / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: demo-skill\ndescription: demo\n---\n")
    return d


def _fake(short, primary, method="symlink", extra=None, settings=None):
    p = {
        "name": short.title(), "short": short,
        "macos_path": primary, "windows_path": primary, "linux_path": primary,
        "sync_method": method, "note": "",
        "extra_dirs_macos": extra or [], "extra_dirs_windows": extra or [],
        "extra_dirs_linux": extra or [],
    }
    if settings:
        p["settings_file"] = settings
        p["settings_mode"] = "skills-switch"
    return p


class TestSyncCoversEveryProduct:
    """No silent skips: every product yields exactly one result tuple."""

    def _run(self, tmp_path, products, force=False):
        central = tmp_path / "central"
        central.mkdir()
        _mk_skill(central)
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products):
            return core.sync_skill("demo-skill", verbose=False, force=force)

    def test_every_product_gets_a_result(self, tmp_path):
        d = tmp_path / "d"; d.mkdir()
        products = [
            _fake("native-prod", d, method="native"),
            _fake("pack-prod", None, method="pack"),
            _fake("linked-prod", tmp_path / "l1"),
            _fake("nopath-prod", None),           # e.g. no linux build
        ]
        results = self._run(tmp_path, products)["demo-skill"]
        assert {s for s, ok, m in results} == {_short(p) for p in products}

    def test_methods_use_known_vocabulary(self, tmp_path):
        d = tmp_path / "d"; d.mkdir()
        products = [
            _fake("native-prod", d, method="native"),
            _fake("pack-prod", None, method="pack"),
            _fake("linked-prod", tmp_path / "l1"),
            _fake("nopath-prod", None),
        ]
        results = {s: (ok, m) for s, ok, m in self._run(tmp_path, products)["demo-skill"]}
        assert results["native-prod"][1] == "native"
        assert results["pack-prod"][1] == "pack"
        assert results["linked-prod"][1] in ("junction", "symlink", "copy")
        assert results["nopath-prod"][1] == "n/a"

    def test_shared_dir_synced_once(self, tmp_path):
        shared_target = tmp_path / "shared"
        products = [
            _fake("primary-prod", shared_target),
            _fake("shadow-prod", shared_target),
        ]
        results = self._run(tmp_path, products)["demo-skill"]
        by_short = {s: (ok, m) for s, ok, m in results}
        assert by_short["shadow-prod"] == (True, "shared->primary-prod")
        assert (shared_target / "demo-skill").exists()   # created exactly once

    def test_conflicting_real_dir_protected(self, tmp_path):
        target = tmp_path / "prod"
        target.mkdir()
        user_dir = target / "demo-skill"
        user_dir.mkdir()
        (user_dir / "local-edit.md").write_text("user work")

        products = [_fake("prod", target)]
        results = self._run(tmp_path, products)["demo-skill"]
        assert results == [("prod", False, "conflict")]
        assert (user_dir / "local-edit.md").exists()     # user data intact

    def test_force_overrides_conflict(self, tmp_path):
        target = tmp_path / "prod"
        target.mkdir()
        user_dir = target / "demo-skill"
        user_dir.mkdir()
        (user_dir / "local-edit.md").write_text("user work")

        products = [_fake("prod", target)]
        results = self._run(tmp_path, products, force=True)["demo-skill"]
        assert results[0][1] is True
        assert results[0][2] in ("junction", "symlink", "copy")
        assert not (user_dir / "local-edit.md").exists()

    def test_settings_not_written_for_uninstalled_product(self, tmp_path):
        """A9: no settings.json litter for products absent from the machine."""
        target = tmp_path / "prod"           # product root does not exist
        settings = tmp_path / "prod-root" / "settings.json"
        products = [_fake("prod", target, settings=settings)]
        self._run(tmp_path, products)
        assert not settings.exists()

    def test_settings_written_for_installed_product(self, tmp_path):
        target = tmp_path / "prod"
        target.mkdir()                        # installed: product root exists
        settings = tmp_path / "prod-root" / "settings.json"
        settings.parent.mkdir()
        products = [_fake("prod", target, settings=settings)]
        self._run(tmp_path, products)
        data = json.loads(settings.read_text(encoding="utf-8"))
        assert data["skills"]["demo-skill"] is True


class TestConcurrentSync:
    """6.1: sync_skill dispatches per-product sync through a thread pool.
    These lock the safety invariants the threading introduces - result order,
    shared-dir dedup, settings.json atomicity - so a future refactor can't
    silently regress them.
    """

    def test_result_sequence_follows_products_order(self, tmp_path):
        """Even though workers finish in arbitrary order, sync_results must
        be returned in the original PRODUCTS order (tests assert by index)."""
        products = [_fake(f"p{i:02d}", tmp_path / f"dir{i}") for i in range(15)]
        # Make a few dirs already exist so some products take the 'installed'
        # path and some do "no target" work - mixed timings.
        for i in (0, 4, 8, 12):
            (tmp_path / f"dir{i}").mkdir()
        central = tmp_path / "central"; central.mkdir()
        _mk_skill(central)
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products):
            results = core.sync_skill("demo-skill", verbose=False)
        shorts = [s for s, _, _ in results["demo-skill"]]
        assert shorts == [f"p{i:02d}" for i in range(15)]

    def test_shared_dir_dedup_under_concurrent_execution(self, tmp_path):
        """Concurrent threads racing on the same target path must still yield
        exactly one primary sync + N-1 ``shared->primary`` reports."""
        shared = tmp_path / "shared"; shared.mkdir()
        # 5 products sharing the same target - any of them could "win"
        # the dedup race; the rest must report shared->winner.
        products = [_fake(f"p{i}", shared) for i in range(5)]
        central = tmp_path / "central"; central.mkdir()
        _mk_skill(central)
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products):
            results = core.sync_skill("demo-skill", verbose=False)
        outcomes = [(s, ok, m) for s, ok, m in results["demo-skill"]]
        primaries = [(s, m) for s, ok, m in outcomes if ok and m != "shared->p0"]
        shadowed = [(s, m) for s, ok, m in outcomes if m.startswith("shared->")]
        assert len(primaries) == 1, f"expected exactly 1 primary, got {primaries}"
        assert len(shadowed) == 4, f"expected 4 shadowed, got {shadowed}"
        # And the link was created exactly once.
        assert (shared / "demo-skill").exists()

    def test_audit_all_preserves_sorted_order_under_concurrency(self, tmp_path):
        """6.2: analyze_all runs per-skill audits concurrently but must
        return reports in the same sorted() order the serial version did."""
        from agent_skill_manager.services.audit import analyze_all
        central = tmp_path / "central"; central.mkdir()
        names = ["zebra-skill", "beta-skill", "alpha-skill", "mu-skill", "gamma-skill"]
        for n in names:
            d = central / n; d.mkdir()
            (d / "SKILL.md").write_text(f"---\nname: {n}\n---\n# body\n",
                              encoding="utf-8")
        reports = analyze_all(central)
        assert [r["skill"] for r in reports] == sorted(names)


# ------------------------------------------------------- status contract

class TestStatusContract:
    def test_every_product_listed_with_known_status(self, tmp_path):
        central = tmp_path / "central"
        central.mkdir()
        _mk_skill(central)
        d = tmp_path / "linked"; d.mkdir()
        products = [
            _fake("native-prod", d, method="native"),
            _fake("pack-prod", None, method="pack"),
            _fake("linked-prod", d),
            _fake("shadow-prod", d),
            _fake("nopath-prod", None),
        ]
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products):
            entries = core.get_status("demo-skill")

        by_short = {e["product_short"]: e["status"] for e in entries}
        assert set(by_short) == {_short(p) for p in products}
        known = {"ok", "missing", "manual", "packed", "stale", "n/a"}
        assert all(s in known for s in by_short.values())
        assert by_short["native-prod"] == "ok"
        assert by_short["pack-prod"] == "manual"
        assert by_short["nopath-prod"] == "n/a"
        # shadow shares the dir -> same verdict as primary, no second lookup
        assert by_short["shadow-prod"] == by_short["linked-prod"] == "missing"
        # A2 (health check 2026-10-31): n/a rows carry a machine-readable
        # reason; other rows must not invent one.
        reason_by_short = {e["product_short"]: e.get("reason") for e in entries}
        assert reason_by_short["nopath-prod"] == f"no {core._platform_key()} build"
        assert reason_by_short["native-prod"] is None

    def test_pack_status_transitions(self, tmp_path):
        central = tmp_path / "central"
        central.mkdir()
        skill = _mk_skill(central)
        with patch.object(core, "CENTRAL_DIR", central):
            assert core._pack_status(skill) == "manual"

            zip_path = central / "demo-skill.zip"
            zip_path.write_bytes(b"zip")
            assert core._pack_status(skill) == "packed"

            time.sleep(0.01)
            (skill / "SKILL.md").write_text("---\nname: demo-skill\ndescription: changed\n---\n")
            assert core._pack_status(skill) == "stale"


# ------------------------------------------------------- frontmatter (A4)

class TestProductFrontmatter:
    def test_missing_qwenwork_fields_flagged(self, tmp_path):
        d = tmp_path / "demo-skill"
        d.mkdir()
        (d / "SKILL.md").write_text(
            "---\nname: demo-skill\ndescription: demo\n---\n"
        )
        issues = product_frontmatter_issues(d)
        assert any("qwenwork" in i and "version" in i and "description_zh" in i
                   for i in issues)

    def test_complete_skill_passes(self, tmp_path):
        d = tmp_path / "demo-skill"
        d.mkdir()
        # encoding="utf-8" is mandatory on Windows (default cp1252 can't
        # encode 演示); harmless everywhere else.
        (d / "SKILL.md").write_text(
            "---\nname: demo-skill\nversion: 1.0.0\n"
            "description: demo\ndescription_zh: 演示\n---\n",
            encoding="utf-8",
        )
        assert product_frontmatter_issues(d) == []


# ------------------------------------------------------- adopt all (A7)

class TestAdoptAllVerbosePath:
    def test_adopt_all_does_not_crash_with_skills_found(self, tmp_path):
        """Regression: the CLI runs verbose=True; a stale duplicate block
        dereferenced product=None there (TypeError)."""
        central = tmp_path / "central"
        central.mkdir()
        prod_dir = tmp_path / "prod-skills"
        prod_dir.mkdir()
        _mk_skill_central_style(prod_dir, "found-skill")
        products = [_fake("prod", prod_dir)]
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products), \
             patch.object(core, "get_product_path", return_value=prod_dir), \
             patch.object(core, "is_symlink_or_junction", return_value=False):
            result = core.adopt_from_platform("all", verbose=True)
        assert {name for name, ok, _ in result["adopted"]} == {"found-skill"}


def _mk_skill_central_style(parent: Path, name: str) -> Path:
    d = parent / name
    d.mkdir()
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: x\n---\n")
    return d


# ------------------------------------------------------- cli surface (A1)

class TestUsageSurface:
    def test_usage_lists_every_product(self):
        from agent_skill_manager.controllers.cli import USAGE
        for p in PRODUCTS:
            assert p["name"] in USAGE, f"USAGE missing {p['name']}"


# ------------------------------------------------- audit P3 regressions

class TestAuditP3Regressions:
    """P3 items cleared in the post-v0.14.1 audit pass (docs/audit-v0.14.0.md).

    - P3-7: one raising worker must not discard the skill's whole result list
    - P3-8: a ``shared->X`` secondary must not claim success when X failed
    """

    def test_worker_exception_returns_error_tuple(self, tmp_path):
        central = tmp_path / "central"
        central.mkdir()
        _mk_skill(central)
        good = _fake("good-prod", tmp_path / "good")
        bad = _fake("bad-prod", tmp_path / "bad")

        real = core._sync_one_product

        def maybe_raise(skill_dir, p, *args, **kwargs):
            if p["short"] == "bad-prod":
                raise RuntimeError("boom")
            return real(skill_dir, p, *args, **kwargs)

        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", [good, bad]), \
             patch.object(core, "_sync_one_product", side_effect=maybe_raise):
            results = core.sync_skill("demo-skill", verbose=False)

        by_short = {s: (ok, m) for s, ok, m in results["demo-skill"]}
        assert by_short["good-prod"][0] is True          # unaffected sibling
        assert by_short["bad-prod"][0] is False
        assert by_short["bad-prod"][1].startswith("error:")

    def test_shared_dir_failure_propagates_to_secondary(self, tmp_path):
        """Primary hits a conflict -> secondary reports the same failure,
        never ``(True, 'shared->primary')``."""
        shared_target = tmp_path / "shared"
        shared_target.mkdir()
        user_dir = shared_target / "demo-skill"
        user_dir.mkdir()
        (user_dir / "local-edit.md").write_text("user work")

        products = [
            _fake("primary-prod", shared_target),
            _fake("shadow-prod", shared_target),
        ]
        central = tmp_path / "central"
        central.mkdir()
        _mk_skill(central)
        with patch.object(core, "CENTRAL_DIR", central), \
             patch.object(core, "PRODUCTS", products):
            results = core.sync_skill("demo-skill", verbose=False)

        by_short = {s: (ok, m) for s, ok, m in results["demo-skill"]}
        assert by_short["primary-prod"] == (False, "conflict")
        assert by_short["shadow-prod"][0] is False
        assert "shared->" not in by_short["shadow-prod"][1]
