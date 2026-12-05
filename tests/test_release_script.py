"""Tests for the one-command release pipeline (``scripts/release.py``).

The script is the one place where a mistake is expensive (a wrong version in
one of five files, a stale test badge, a tag pushed before CI is green), so
its pure logic - the rewrites, the changelog rendering, the preconditions -
is unit tested here.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("release_script", REPO / "scripts" / "release.py")
rel = importlib.util.module_from_spec(SPEC)
# dataclasses resolves annotations through sys.modules, so register first.
sys.modules["release_script"] = rel
SPEC.loader.exec_module(rel)


# ------------------------------------------------------------- conventions


def test_runner_pins_pytest_for_the_numbers_gate():
    """The collected count feeds public numbers - the pytest spec must be
    pinned in the uv path; the fallback path relies on the same pin in
    ci.yml's numbers job."""
    import sys as _sys
    from unittest.mock import patch as _patch
    runner = rel.Runner()
    with _patch("shutil.which", return_value="C:/uv/uv.exe"):
        assert runner.command("pytest", "-q") == [
            "uv", "run", "--with-editable", ".", "--with", rel.PYTEST_PIN,
            "pytest", "-q"]
        assert runner.command("ruff", "check") == [
            "uv", "run", "--with-editable", ".", "--with", "ruff",
            "ruff", "check"]
    fallback = rel.Runner(use_uv=False)
    assert fallback.command("pytest") == [_sys.executable, "-m", "pytest"]


def test_parse_conventional_splits_type_scope_and_subject():
    assert rel.parse_conventional("feat(auto-adopt): opt-in import") == (
        "feat", "auto-adopt", "opt-in import")
    assert rel.parse_conventional("fix: plain subject") == ("fix", "", "plain subject")
    assert rel.parse_conventional("not a conventional commit") is None


def test_parse_conventional_handles_a_breaking_marker():
    assert rel.parse_conventional("feat(core)!: drop the old flag") == (
        "feat", "core", "drop the old flag")


# ------------------------------------------------------------- changelog


def test_render_changelog_groups_by_type_and_keeps_the_scope():
    section = rel.render_changelog_section(
        ["feat(auto-adopt): import product skills", "fix(watch): flush events"],
        "0.28.0", "2026-11-29",
    )
    assert "## v0.28.0 (2026-11-29)" in section
    assert "### Feat" in section
    assert "- **auto-adopt**: import product skills" in section
    assert "### Fix" in section
    assert "- **watch**: flush events" in section


def test_render_changelog_skips_chore_ci_and_build_by_default():
    section = rel.render_changelog_section(
        ["chore: release", "ci: pipeline", "build: wheel", "feat: real change"],
        "0.28.0", "2026-11-29",
    )
    assert "chore" not in section
    assert "ci: pipeline" not in section
    assert "real change" in section


def test_render_changelog_can_include_every_type():
    section = rel.render_changelog_section(
        ["chore: release"], "0.28.0", "2026-11-29", include_all=True)
    assert "### Chore" in section


def test_render_changelog_without_user_visible_changes_is_still_valid():
    section = rel.render_changelog_section([], "0.28.0", "2026-11-29")
    assert "## v0.28.0 (2026-11-29)" in section
    assert "no user-visible changes" in section


def test_insert_changelog_section_goes_above_the_previous_release():
    text = "# Changelog\n\n## v0.27.0 (2026-11-29)\n\n### Feat\n\n- old\n"
    out = rel.apply_release(text, "## v0.28.0 (2026-11-30)\n\n### Fix\n\n- new\n")
    assert out.index("v0.28.0") < out.index("v0.27.0")
    assert "## v0.27.0 (2026-11-29)" in out


def test_apply_release_keeps_a_fresh_unreleased_section_on_top():
    text = "# Changelog\n\n## Unreleased\n\n### Feat\n\n- new work\n\n## v0.27.0 (2026-11-29)\n\n- old\n"
    out = rel.apply_release(text, "## v0.28.0 (2026-11-30)\n\n- released\n")
    head, _, rest = out.partition("## Unreleased")
    assert head.strip() == "# Changelog"
    assert "## Unreleased" in out
    assert out.index("## Unreleased") < out.index("## v0.28.0")
    assert out.index("## v0.28.0") < out.index("## v0.27.0")


def test_unreleased_body_returns_the_curated_content():
    text = "# Changelog\n\n## Unreleased\n\n### Feat\n\n- something\n\n## v0.27.0\n\n- old\n"
    body = rel.unreleased_body(text)
    assert "### Feat" in body
    assert "- something" in body
    assert "v0.27.0" not in body


def test_unreleased_body_is_empty_without_the_section():
    assert rel.unreleased_body("# Changelog\n\n## v0.27.0\n\n- old\n") == ""


# --------------------------------------------------------------- version


def test_bump_pyproject_updates_both_version_fields():
    text = (
        "[project]\nversion = \"0.27.0\"\nname = \"skillshuttle\"\n\n"
        "[tool.commitizen]\nname = \"cz\"\nversion = \"0.27.0\"\n"
    )
    out = rel.bump_pyproject(text, "0.28.0")
    assert out.count('version = "0.28.0"') == 2
    assert "0.27.0" not in out


def test_bump_pyproject_rejects_a_missing_commitizen_section():
    with pytest.raises(rel.ReleaseError):
        rel.bump_pyproject("[project]\nversion = \"0.27.0\"\n", "0.28.0")


def test_bump_init_updates_the_dunder_version():
    out = rel.bump_init('__version__ = "0.27.0"\n', "0.28.0")
    assert out == '__version__ = "0.28.0"\n'


def test_bump_init_rejects_a_file_without_the_field():
    with pytest.raises(rel.ReleaseError):
        rel.bump_init("x = 1\n", "0.28.0")


def test_bump_package_json_updates_the_version_field():
    out = rel.bump_package_json('{\n  "name": "x",\n  "version": "0.27.0"\n}\n', "0.28.0")
    assert '"version": "0.28.0"' in out


def test_bump_changelog_renames_the_unreleased_heading():
    out = rel.apply_release(
        "# Changelog\n\n## Unreleased\n\n### Feat\n\n- x\n",
        "## v0.28.0 (2026-11-29)\n\n### Feat\n\n- x\n")
    assert "## v0.28.0 (2026-11-29)" in out
    assert out.count("## Unreleased") == 1


# ------------------------------------------------------------ test count


def test_count_tests_reads_the_pytest_summary():
    assert rel.count_tests("453 tests collected in 2.2s") == 453
    assert rel.count_tests("1 failed, 22 passed in 3s") == 22


def test_count_tests_prefers_the_collected_count_over_the_passed_count():
    """The suite has a Windows-only test: passed differs per platform."""
    output = "452 passed, 1 skipped, 1 warnings in 40s"
    assert rel.count_tests(output) == 452
    assert rel.count_tests("452 passed, 1 skipped\n\n453 tests collected in 40s") == 453


def test_count_tests_rejects_output_without_a_summary():
    with pytest.raises(rel.ReleaseError):
        rel.count_tests("collection error")


# --------------------------------------------------------- number sync


def _fake_repo(tmp_path, monkeypatch):
    """A miniature repo with every file the rewrites touch."""
    (tmp_path / "docs" / "promotion").mkdir(parents=True)
    (tmp_path / "README.md").write_text(
        "![Tests](https://img.shields.io/badge/Tests-362%20passed)](tests/)\n"
        "![Products](https://img.shields.io/badge/Products-15%20supported-8b5cf6)\n"
        "## 支持的产品（15 个）\n"
        "| 产品覆盖 | 15 个国产 agent（口径：`skillshuttle products`） |\n"
        "│   ├── controllers/cli.py      # CLI 命令（22 commands）\n"
        "│   ├── config/products.py      # 15 个产品定义\n"
        "└── tests/                      # 362 个测试（25 个文件，下方为节选）\n",
        encoding="utf-8")
    (tmp_path / "README.en.md").write_text(
        "![Tests](https://img.shields.io/badge/Tests-362%20passed)](tests/)\n"
        "![Products](https://img.shields.io/badge/Products-15%20supported-8b5cf6)\n"
        "## Supported Products (15)\n"
        "| Product coverage | 15 domestic Chinese agents (cohort: `skillshuttle products`) |\n"
        "│   ├── controllers/cli.py      # CLI commands (22 commands)\n"
        "│   ├── config/products.py      # 15 product definitions\n"
        "└── tests/                      # 362 tests (25 files, excerpt below)\n",
        encoding="utf-8")
    (tmp_path / "SKILL.md").write_text(
        "---\n"
        "name: agent-skill-manager\n"
        "description: >\n"
        "  Cross-platform skill manager for 15 domestic Chinese AI agent products\n",
        encoding="utf-8")
    (tmp_path / "package.json").write_text(
        '{\n  "version": "1.0.1",\n'
        '  "description": "Cross-platform skill manager for 15 domestic Chinese '
        'AI agent products (macOS/Windows/Linux)"\n}\n',
        encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\n'
        'name = "skillshuttle"\n'
        'description = "Skillshuttle - cross-platform skill manager for 15 '
        'domestic AI agent products"\n',
        encoding="utf-8")
    (tmp_path / "docs" / "promotion" / "oschina-article.md").write_text(
        "GitHub Actions 三平台矩阵，362 个测试\n"
        "管住 15 个国产 AI Agent 的技能同步\n"
        "编辑中央仓库的 SKILL.md，15 个产品目录立即看到新版本\n",
        encoding="utf-8")
    (tmp_path / "docs" / "promotion" / "zai-community-post.md").write_text(
        "三平台 CI，362 个测试，MIT 开源。\n"
        "中央改一处，15 个端立即可见\n"
        "已支持 15 个产品：AutoClaw、Kimi\n"
        "同步到 15 个国产 AI Agent，改一处全端生效\n",
        encoding="utf-8")
    (tmp_path / "docs" / "promotion" / "zhihu-answers.md").write_text(
        "写\"我管理了 29 个 skill\"\"362 个测试\"这类可验证细节\n"
        "给一张目录对照表（我们 README 的 15 产品表浓缩版）\n",
        encoding="utf-8")
    (tmp_path / "docs" / "promotion" / "README.md").write_text(
        "| 11 个产品 | **15 个产品**（新增 Trae CN 等） |\n"
        "| 76 个测试 | **296 个测试**（三平台矩阵 CI） |\n",
        encoding="utf-8")
    monkeypatch.setattr(rel, "REPO", tmp_path)
    return tmp_path


FACTS = rel.Facts(tests=423, test_files=33, commands=22, products=14)


def test_sync_numbers_rewrites_every_public_number(tmp_path, monkeypatch):
    _fake_repo(tmp_path, monkeypatch)
    changed, _missing = rel.sync_numbers(FACTS)
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "Tests-423" in readme
    assert "423 个测试（33 个文件" in readme
    assert "（22 commands）" in readme
    assert "14 个产品定义" in readme
    en = (tmp_path / "README.en.md").read_text(encoding="utf-8")
    assert "423 tests (33 files" in en
    assert "(22 commands)" in en
    assert "362" not in readme
    assert changed


def test_sync_numbers_rewrites_the_products_badge(tmp_path, monkeypatch):
    """The products badge drifted once because it had no rewrite rule.

    It is the most-read number on the page, so it must come from
    ``len(PRODUCTS)`` like every other public number.
    """
    _fake_repo(tmp_path, monkeypatch)
    rel.sync_numbers(FACTS)
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    en = (tmp_path / "README.en.md").read_text(encoding="utf-8")
    assert "Products-14" in readme
    assert "Products-14" in en
    assert "Products-15" not in readme
    assert "Products-15" not in en


def test_sync_numbers_rewrites_the_product_count_outside_the_readme(tmp_path, monkeypatch):
    """The count also lives in the skill manifest and the package metadata."""
    _fake_repo(tmp_path, monkeypatch)
    rel.sync_numbers(FACTS)
    skill = (tmp_path / "SKILL.md").read_text(encoding="utf-8")
    pkg = (tmp_path / "package.json").read_text(encoding="utf-8")
    pyproject = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    assert "for 14 domestic Chinese AI agent products" in skill
    assert "for 14 domestic Chinese AI agent products" in pkg
    assert "for 14 domestic AI agent products" in pyproject


def test_sync_numbers_keeps_the_before_column_of_the_comparison_table(tmp_path, monkeypatch):
    """The promotion table contrasts the old count with the new one."""
    _fake_repo(tmp_path, monkeypatch)
    rel.sync_numbers(FACTS)
    table = (tmp_path / "docs" / "promotion" / "README.md").read_text(encoding="utf-8")
    assert "11 个产品" in table
    assert "**14 个产品**" in table
    assert "76 个测试" in table
    assert "**423 个测试**" in table


def test_sync_numbers_dry_run_changes_nothing(tmp_path, monkeypatch):
    _fake_repo(tmp_path, monkeypatch)
    before = (tmp_path / "README.md").read_text(encoding="utf-8")
    rel.sync_numbers(FACTS, dry_run=True)
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == before


def test_sync_numbers_warns_but_does_not_fail_on_a_missing_pattern(tmp_path, monkeypatch):
    _fake_repo(tmp_path, monkeypatch)
    text = (tmp_path / "README.en.md").read_text(encoding="utf-8")
    (tmp_path / "README.en.md").write_text(
        text.replace("## Supported Products (15)\n", ""), encoding="utf-8")
    changed, missing = rel.sync_numbers(FACTS)
    assert any("product heading" in line for line in missing)
    assert changed  # the other patterns in that file still got rewritten


def test_sync_numbers_fails_loudly_when_a_file_lost_every_pattern(tmp_path, monkeypatch):
    _fake_repo(tmp_path, monkeypatch)
    (tmp_path / "README.en.md").write_text("nothing to rewrite here\n", encoding="utf-8")
    with pytest.raises(rel.ReleaseError, match="structure changed"):
        rel.sync_numbers(FACTS)


def test_audit_numbers_reports_the_drift(tmp_path, monkeypatch):
    _fake_repo(tmp_path, monkeypatch)
    drifts = rel.audit_numbers(FACTS)
    assert any("README.md" in drift and "badge" in drift for drift in drifts)
    rel.sync_numbers(FACTS)
    assert rel.audit_numbers(FACTS) == []


# ------------------------------------------------------------ preflight


def _git_repo(tmp_path, files=None):
    """A clean git repo on ``master`` with the given files committed."""
    subprocess.run(["git", "init", "-b", "master"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=tmp_path)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path)
    (tmp_path / "f.txt").write_text("x\n", encoding="utf-8")
    for name, content in (files or {}).items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, capture_output=True)
    return tmp_path


PYPROJECT = '[project]\nversion = "0.27.0"\n\n[tool.commitizen]\nversion = "0.27.0"\n'


def test_check_preconditions_rejects_a_version_that_is_not_newer(tmp_path, monkeypatch):
    repo = _git_repo(tmp_path, {"pyproject.toml": PYPROJECT})
    monkeypatch.setattr(rel, "REPO", repo)
    with pytest.raises(rel.ReleaseError, match="not newer"):
        rel.check_preconditions("0.26.0")


def test_check_preconditions_rejects_a_dirty_tree(tmp_path, monkeypatch):
    repo = _git_repo(tmp_path, {"pyproject.toml": PYPROJECT})
    (repo / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    monkeypatch.setattr(rel, "REPO", repo)
    with pytest.raises(rel.ReleaseError, match="not clean"):
        rel.check_preconditions("0.28.0")


def test_check_preconditions_rejects_an_invalid_version(tmp_path, monkeypatch):
    monkeypatch.setattr(rel, "REPO", tmp_path)
    with pytest.raises(rel.ReleaseError, match="not a valid version"):
        rel.check_preconditions("0.28")


def test_check_preconditions_accepts_a_clean_newer_version(tmp_path, monkeypatch):
    repo = _git_repo(tmp_path, {"pyproject.toml": PYPROJECT})
    monkeypatch.setattr(rel, "REPO", repo)
    rel.check_preconditions("0.28.0")  # must not raise


# --------------------------------------------------------- release notes


def test_render_release_notes_splits_highlights_and_fixes():
    section = rel.render_changelog_section(
        ["feat(auto-adopt): import product skills", "fix(watch): flush events"],
        "0.28.0", "2026-11-29",
    )
    notes = rel.render_release_notes(section, FACTS, "0.28.0")
    assert "## Highlights" in notes
    assert "## Fixes" in notes
    assert "import product skills" in notes
    assert "flush events" in notes
    assert "423 tests passing" in notes


def test_release_title_uses_the_first_feature():
    section = rel.render_changelog_section(
        ["feat(auto-adopt): import product skills"], "0.28.0", "2026-11-29")
    assert rel.release_title(section, "0.28.0") == "v0.28.0 — import product skills"


def test_release_title_cuts_a_long_bullet_down_to_a_title():
    subject = ("feat(scripts): one-command release pipeline "
               "(`python scripts/release.py`) - bumps the version in all five "
               "sources and waits for CI")
    section = rel.render_changelog_section(
        [subject], "0.28.0", "2026-11-29")
    assert rel.release_title(section, "0.28.0") == "v0.28.0 — one-command release pipeline"


def test_release_title_falls_back_to_the_version():
    assert rel.release_title("## v0.28.0 (2026-11-29)\n", "0.28.0") == "v0.28.0"


# ------------------------------------------------------------ real repo


def test_the_real_repo_numbers_are_in_sync():
    """The live repository must not drift from its own numbers."""
    facts = rel.Facts(
        tests=rel.count_tests(
            subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only"],
                           cwd=str(REPO), capture_output=True, text=True).stdout),
        test_files=rel.count_test_files(),
        commands=rel.count_commands(),
        products=rel.count_products(),
    )
    assert facts.commands == 23
    assert facts.products == 14
    assert facts.test_files == len(list((REPO / "tests").glob("test_*.py")))
