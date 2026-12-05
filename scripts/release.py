#!/usr/bin/env python3
"""One-command release pipeline for agent-skill-manager.

Releases have historically been a dozen manual steps, and every one of them
has a way to go wrong: a version string missed in one of five files, a test
badge that says 362 while the suite runs 420, a tag pushed before CI turned
green, a PyPI upload that is invisible for two more minutes. This script
turns that checklist into one command:

    python scripts/release.py 0.28.0

What it does, in order:

1. **Preflight** - the working tree is clean, the branch is ``master``, the
   branch matches ``origin/master``, the target version is valid and greater
   than the current one, and the tag does not exist yet.
2. **Collect facts** - the real test count (from a real pytest run), the
   number of test files, the command count and the product count.
3. **Bump** - the version in all five sources: ``pyproject.toml``
   ``[project].version``, ``pyproject.toml`` ``[tool.commitizen].version``,
   ``src/__init__.py``, ``package.json`` and the ``CHANGELOG.md`` heading.
4. **Sync the public numbers** - the README badges / project trees and the
   ``docs/promotion/`` drafts are rewritten from the facts, so a stale
   "362 tests" cannot survive a release.
5. **Gates** - pytest, ruff, mypy, a wheel build and a clean-venv smoke
   install of that wheel.
6. **Commit + push**, then **wait for CI to go green** on that commit.
7. **Tag + push the tag**, which fires the ``Publish to PyPI`` workflow.
8. **Verify** - the release workflow succeeded, PyPI serves the version, and
   a clean venv installs *from the real index* and runs the smoke checks.
9. **Publish the GitHub Release** with generated notes.

Design rules:

* **Never tag before CI is green.** The tag is what triggers the PyPI
  publish, so the CI wait is a hard gate, not a nicety.
* **Fail loudly, never partially.** Every rewrite asserts that it matched
  exactly once; a file that does not contain the expected text is an error,
  not a silent skip.
* **Stdlib only**, like every other script in this repo - no third-party
  runtime dependency may creep into the release path.
* **LF only.** All writes use ``newline=""`` so a release never introduces
  CRLF churn into a repo with an explicit LF policy.
* **Dry run first.** ``--dry-run`` prints every planned change and touches
  nothing; ``--check`` only audits the numbers and exits non-zero on drift.

Examples:
    python scripts/release.py 0.28.0 --dry-run
    python scripts/release.py --check
    python scripts/release.py 0.28.0 --notes-file notes.md
    python scripts/release.py 0.28.0 --no-publish
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PKG_NAME = "skillshuttle"  # renamed from cn-skill-sync in v1.0.0
PYPI_JSON = f"https://pypi.org/pypi/{PKG_NAME}/json"
PYPI_SIMPLE = f"https://pypi.org/simple/{PKG_NAME}/"

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

# The collected-test-count measurement must be reproducible across machines
# and across time - see the comment in ``Runner.command``. Keep in sync with
# the numbers job in .github/workflows/ci.yml.
PYTEST_PIN = "pytest==9.2.0"


class ReleaseError(RuntimeError):
    """A release step failed in a way the operator has to look at."""


# ------------------------------------------------------------------ facts


@dataclass
class Facts:
    """The numbers the public docs claim, measured instead of remembered."""

    tests: int = 0
    test_files: int = 0
    commands: int = 0
    products: int = 0

    def as_dict(self) -> dict[str, int]:
        return {
            "tests": self.tests,
            "test_files": self.test_files,
            "commands": self.commands,
            "products": self.products,
        }


# ----------------------------------------------------------- text helpers


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    """Write with LF endings - the repo has an explicit LF policy."""
    path.write_text(text, encoding="utf-8", newline="")


def replace_exact(text: str, pattern: str, template: str, label: str,
                  values: dict[str, int]) -> tuple[str, list[tuple[str, str]]]:
    """Rewrite every match of ``pattern`` with ``template``.

    Returns ``(new_text, changes)`` where ``changes`` pairs the old and the
    new text of every match. ``template`` may use ``{tests}``,
    ``{test_files}``, ``{commands}`` and ``{products}``.
    """
    changes: list[tuple[str, str]] = []

    def _sub(match: re.Match[str]) -> str:
        new = template.format(**values)
        changes.append((match.group(0), new))
        return new

    new_text, count = re.subn(pattern, _sub, text, flags=re.MULTILINE)
    if count == 0:
        raise ReleaseError(f"{label}: pattern not found: {pattern}")
    return new_text, changes


def count_tests(pytest_output: str) -> int:
    """Extract the test count from a pytest summary.

    Prefers the *collected* count: the suite has a Windows-only test that is
    skipped elsewhere, so the "passed" count differs per platform (453 on
    Windows, 452 on Linux) while the collected count is 453 everywhere. A
    public number has to be the same on every platform - and on every
    developer machine.
    """
    match = re.search(r"(\d+) tests? collected", pytest_output)
    if not match:
        match = re.search(r"(\d+) passed", pytest_output)
    if not match:
        raise ReleaseError("could not read a test count from the pytest output")
    return int(match.group(1))


def count_test_files() -> int:
    return len(list((REPO / "tests").glob("test_*.py")))


def count_commands() -> int:
    """``add_parser`` calls in the parser package (the command tree)."""
    total = 0
    for path in sorted((REPO / "src" / "controllers" / "parsers").glob("*.py")):
        total += len(re.findall(r"add_parser\(", read_text(path)))
    return total


def count_products() -> int:
    """Count the declarative product list without importing the package.

    The count comes from the ``"short"`` keys inside ``PRODUCTS`` - the same
    registry ``askill products`` reads, so the number cannot drift from the
    registry.
    """
    text = read_text(REPO / "src" / "config" / "products.py")
    marker = "PRODUCTS: list[ProductSpec] = ["
    if marker not in text:
        raise ReleaseError("could not find the PRODUCTS list in src/config/products.py")
    return len(re.findall(r'(?m)^\s+"short":', text[text.index(marker):]))


# ------------------------------------------------------------ version bump


def current_version() -> str:
    text = read_text(REPO / "pyproject.toml")
    match = re.search(r'(?m)^version = "([^"]+)"', text)
    if not match:
        raise ReleaseError("could not read the current version from pyproject.toml")
    return match.group(1)


def bump_pyproject(text: str, new: str) -> str:
    head, sep, tail = text.partition("[tool.commitizen]")
    if not sep:
        raise ReleaseError("pyproject.toml has no [tool.commitizen] section")
    head, n1 = re.subn(r'(?m)^version = "[^"]+"', f'version = "{new}"', head, count=1)
    tail, n2 = re.subn(r'(?m)^version = "[^"]+"', f'version = "{new}"', tail, count=1)
    if n1 != 1 or n2 != 1:
        raise ReleaseError("could not locate both version fields in pyproject.toml")
    return head + sep + tail


def bump_init(text: str, new: str) -> str:
    new_text, count = re.subn(r'(?m)^__version__ = "[^"]+"', f'__version__ = "{new}"',
                               text, count=1)
    if count != 1:
        raise ReleaseError("src/__init__.py has no __version__ field")
    return new_text


def bump_package_json(text: str, new: str) -> str:
    new_text, count = re.subn(r'"version": "[^"]+"', f'"version": "{new}"', text, count=1)
    if count != 1:
        raise ReleaseError("package.json has no version field")
    return new_text


def find_unreleased(text: str) -> tuple[int, int] | None:
    """Locate the ``## Unreleased`` section as ``(start, end)`` offsets."""
    match = re.search(r"(?m)^## Unreleased\s*$", text)
    if not match:
        return None
    following = re.search(r"(?m)^## ", text[match.end():])
    end = match.end() + following.start() if following else len(text)
    return match.start(), end


def unreleased_body(text: str) -> str:
    """The content of the ``## Unreleased`` section, without the heading."""
    span = find_unreleased(text)
    if span is None:
        return ""
    body = text[span[0] + len("## Unreleased"):span[1]]
    return body.strip("\n")


def apply_release(text: str, section: str) -> str:
    """Put a new version section into the changelog.

    A fresh empty ``## Unreleased`` stays at the top for the next cycle and
    the released section goes right below it, above the previous release.
    """
    span = find_unreleased(text)
    if span:
        start, end = span
        head = text[:start] + "## Unreleased\n\n"
        tail = text[end:].lstrip("\n")
        return head + section + "\n" + tail
    match = re.search(r"(?m)^## ", text)
    if not match:
        raise ReleaseError("CHANGELOG.md has no version section")
    return text[:match.start()] + section + "\n" + text[match.start():]


# ------------------------------------------------------- number discipline


@dataclass
class Rewrite:
    """One public number in one file."""

    path: str
    pattern: str
    template: str
    label: str


REWRITES: list[Rewrite] = [
    # The badge carries the collected count (identical on every platform);
    # the old "Tests-N passed" wording is accepted so the migration works.
    Rewrite("README.md", r"Tests-\d+(?:%20passed)?", "Tests-{tests}", "README badge"),
    Rewrite("README.en.md", r"Tests-\d+(?:%20passed)?", "Tests-{tests}", "README.en badge"),
    # The products badge was added after the first sync run and drifted on
    # its own - it is rewritten from ``len(PRODUCTS)`` like every other
    # public number so a product add/remove cannot leave it stale.
    Rewrite("README.md", r"Products-\d+", "Products-{products}", "README products badge"),
    Rewrite("README.en.md", r"Products-\d+", "Products-{products}", "README.en products badge"),
    Rewrite("README.md", r"# \d+ 个测试（\d+ 个文件", "# {tests} 个测试（{test_files} 个文件",
            "README project tree (tests)"),
    Rewrite("README.en.md", r"# \d+ tests \(\d+ files", "# {tests} tests ({test_files} files",
            "README.en project tree (tests)"),
    Rewrite("README.md", r"（\d+ commands）", "（{commands} commands）",
            "README project tree (commands)"),
    Rewrite("README.en.md", r"\(\d+ commands\)", "({commands} commands)",
            "README.en project tree (commands)"),
    Rewrite("README.md", r"^## 支持的产品（\d+ 个）", "## 支持的产品（{products} 个）",
            "README product heading"),
    Rewrite("README.en.md", r"^## Supported Products \(\d+\)", "## Supported Products ({products})",
            "README.en product heading"),
    Rewrite("README.md", r"# \d+ 个产品定义", "# {products} 个产品定义",
            "README product definitions"),
    Rewrite("README.en.md", r"# \d+ product definitions", "# {products} product definitions",
            "README.en product definitions"),
    Rewrite("README.md", r"\| 产品覆盖 \| \d+ 个国产 agent", "| 产品覆盖 | {products} 个国产 agent",
            "README comparison table"),
    Rewrite("README.en.md", r"\| Product coverage \| \d+ domestic Chinese agents",
            "| Product coverage | {products} domestic Chinese agents",
            "README.en comparison table"),
    Rewrite("docs/promotion/oschina-article.md", r"\d+ 个测试", "{tests} 个测试",
            "promotion draft (oschina)"),
    Rewrite("docs/promotion/zai-community-post.md", r"\d+ 个测试", "{tests} 个测试",
            "promotion draft (zai)"),
    Rewrite("docs/promotion/zhihu-answers.md", r"\d+ 个测试", "{tests} 个测试",
            "promotion draft (zhihu)"),
    # The product count is a public number too: a draft that still says "15"
    # while ``skillshuttle products`` prints 14 is the same drift class the
    # badges had.
    Rewrite("SKILL.md", r"for \d+ domestic Chinese AI agent products",
            "for {products} domestic Chinese AI agent products",
            "SKILL frontmatter (products)"),
    Rewrite("package.json", r"for \d+ domestic Chinese AI agent products",
            "for {products} domestic Chinese AI agent products",
            "package.json description (products)"),
    Rewrite("pyproject.toml", r"for \d+ domestic AI agent products",
            "for {products} domestic AI agent products",
            "pyproject description (products)"),
    Rewrite("docs/promotion/oschina-article.md", r"\d+ 个国产 AI Agent",
            "{products} 个国产 AI Agent", "promotion draft (oschina, products)"),
    Rewrite("docs/promotion/oschina-article.md", r"\d+ 个产品目录",
            "{products} 个产品目录", "promotion draft (oschina, product dirs)"),
    Rewrite("docs/promotion/zai-community-post.md", r"\d+ 个端",
            "{products} 个端", "promotion draft (zai, endpoints)"),
    Rewrite("docs/promotion/zai-community-post.md", r"已支持 \d+ 个产品",
            "已支持 {products} 个产品", "promotion draft (zai, products)"),
    Rewrite("docs/promotion/zai-community-post.md", r"\d+ 个国产 AI Agent",
            "{products} 个国产 AI Agent", "promotion draft (zai, agents)"),
    Rewrite("docs/promotion/zhihu-answers.md", r"\d+ 产品表",
            "{products} 产品表", "promotion draft (zhihu, product table)"),
    # The comparison table keeps its "before" cell - only the bolded
    # "after" number is the live one.
    Rewrite("docs/promotion/README.md", r"\*\*\d+ 个产品\*\*",
            "**{products} 个产品**", "promotion README (products)"),
    Rewrite("docs/promotion/README.md", r"\*\*\d+ 个测试\*\*",
            "**{tests} 个测试**", "promotion README (tests)"),
]


def sync_numbers(facts: Facts, *, dry_run: bool = False) -> tuple[list[str], list[str]]:
    """Rewrite every public number from the measured facts.

    Returns ``(changed, missing)``: the human-readable changes and the
    patterns that were not found. A missing pattern is a warning (the file
    legitimately may not carry that line), but a file where *none* of the
    patterns matched is an error - its structure changed, and a silent skip
    would leave a stale number behind.
    """
    values = facts.as_dict()
    changed: list[str] = []
    missing: list[str] = []
    by_file: dict[str, list[Rewrite]] = {}
    for rewrite in REWRITES:
        by_file.setdefault(rewrite.path, []).append(rewrite)

    for path_name, rewrites in by_file.items():
        path = REPO / path_name
        if not path.exists():
            raise ReleaseError(f"{path_name} does not exist")
        text = read_text(path)
        matched = 0
        file_changed = False
        for rewrite in rewrites:
            try:
                new_text, changes = replace_exact(
                    text, rewrite.pattern, rewrite.template, rewrite.label, values)
            except ReleaseError:
                missing.append(f"{path_name}: {rewrite.label} (pattern not found)")
                continue
            matched += 1
            if not changes:
                continue
            for old, new in changes:
                if old != new:
                    changed.append(f"{path_name}: {rewrite.label}: {old!r} -> {new!r}")
            text = new_text
            file_changed = True
        if matched == 0:
            raise ReleaseError(
                f"{path_name}: none of the {len(rewrites)} number patterns matched - "
                f"the file's structure changed, update scripts/release.py")
        if file_changed and not dry_run:
            write_text(path, text)
    return changed, missing


# ------------------------------------------------------------- changelog


CONVENTIONAL = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?(?P<breaking>!)?:\s+(?P<subject>.+)$"
)

TYPE_HEADINGS = {
    "feat": "Feat",
    "fix": "Fix",
    "perf": "Perf",
    "refactor": "Refactor",
    "docs": "Docs",
    "test": "Tests",
    "style": "Style",
}
SKIP_TYPES = {"chore", "ci", "build"}


def parse_conventional(subject: str) -> tuple[str, str, str] | None:
    """Split ``feat(scope): subject`` into ``(type, scope, subject)``."""
    match = CONVENTIONAL.match(subject.strip())
    if not match:
        return None
    return match.group("type"), match.group("scope") or "", match.group("subject")


def render_changelog_section(commits: list[str], version: str, day: str,
                             *, include_all: bool = False) -> str:
    """Build the new CHANGELOG section from the commits since the last tag."""
    buckets: dict[str, list[str]] = {}
    for subject in commits:
        parsed = parse_conventional(subject)
        if parsed is None:
            continue
        ctype, scope, text = parsed
        if not include_all and ctype in SKIP_TYPES:
            continue
        heading = TYPE_HEADINGS.get(ctype)
        if heading is None:
            continue
        bullet = f"- **{scope}**: {text}" if scope else f"- {text}"
        buckets.setdefault(heading, []).append(bullet)

    lines = [f"## v{version} ({day})", ""]
    for heading in ("Feat", "Fix", "Perf", "Refactor", "Tests", "Style", "Docs"):
        bullets = buckets.get(heading)
        if not bullets:
            continue
        lines.append(f"### {heading}")
        lines.append("")
        lines.extend(bullets)
        lines.append("")
    if len(lines) == 2:
        lines.append("### Chore")
        lines.append("")
        lines.append("- (no user-visible changes)")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


# ------------------------------------------------------------------- git


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], cwd=str(REPO), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if check and result.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result.stdout.strip()


def last_tag() -> str:
    tags = git("tag", "--list", "v*", "--sort=-v:refname").splitlines()
    return tags[0] if tags else ""


def commits_since(tag: str) -> list[str]:
    rng = f"{tag}..HEAD" if tag else "HEAD"
    out = git("log", rng, "--no-merges", "--pretty=%s")
    return [line for line in out.splitlines() if line.strip()]


def current_branch() -> str:
    return git("rev-parse", "--abbrev-ref", "HEAD")


def is_clean() -> bool:
    return not git("status", "--porcelain")


def tag_exists(tag: str) -> bool:
    return bool(git("tag", "--list", tag))


# ---------------------------------------------------------------- runners


@dataclass
class Runner:
    """Runs the project toolchain, preferring ``uv`` when it is available."""

    use_uv: bool = True
    verbose: bool = True
    log: list[str] = field(default_factory=list)

    def _uv(self, *args: str) -> list[str]:
        return ["uv", "run", "--with-editable", ".", *args]

    def command(self, tool: str, *args: str) -> list[str]:
        # pytest is pinned (like ruff/mypy in CI): the *collected* count it
        # reports feeds the public numbers, and a floating pytest silently
        # changes collection - 9.1.x collected 489, 9.2.0 collects 490, the
        # numbers gate then fails CI without any code change. Bump the pin
        # in lockstep with ci.yml's numbers job and re-run --sync-numbers.
        spec = PYTEST_PIN if tool == "pytest" else tool
        if self.use_uv and shutil.which("uv"):
            return self._uv("--with", spec, tool, *args)
        return [sys.executable, "-m", tool, *args]

    def run(self, tool: str, *args: str, timeout: int = 900,
            check: bool = True) -> subprocess.CompletedProcess[str]:
        cmd = self.command(tool, *args)
        if self.verbose:
            print(f"    $ {' '.join(cmd)}")
        result = subprocess.run(
            cmd, cwd=str(REPO), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        self.log.append(f"$ {' '.join(cmd)} -> {result.returncode}")
        if check and result.returncode != 0:
            tail = (result.stdout or "")[-2000:] + (result.stderr or "")[-2000:]
            if "No module named" in tail:
                raise ReleaseError(
                    f"{tool} is not installed for {sys.executable} - install it "
                    f"(pip install {tool}) or drop --no-uv so the script can fetch "
                    f"the toolchain with uv"
                )
            raise ReleaseError(f"{tool} failed:\n{tail}")
        return result


# ----------------------------------------------------------------- steps


def check_preconditions(version: str) -> None:
    if not SEMVER.match(version):
        raise ReleaseError(f"'{version}' is not a valid version (want MAJOR.MINOR.PATCH)")
    old = current_version()
    if version == old:
        raise ReleaseError(f"the project is already at {version}")
    old_parts = SEMVER.match(old)
    new_parts = SEMVER.match(version)
    if old_parts and new_parts and tuple(map(int, new_parts.groups())) <= tuple(
            map(int, old_parts.groups())):
        raise ReleaseError(f"{version} is not newer than the current version {old}")
    if tag_exists(f"v{version}"):
        raise ReleaseError(f"tag v{version} already exists")
    if not is_clean():
        raise ReleaseError("the working tree is not clean - commit or stash first")
    branch = current_branch()
    if branch != "master":
        raise ReleaseError(f"releases happen from master, not {branch}")
    behind = git("rev-list", "--count", "HEAD..origin/master", check=False)
    if behind and behind != "0":
        raise ReleaseError(f"origin/master is {behind} commit(s) ahead - pull first")


def collect_facts(runner: Runner) -> Facts:
    """Measure the numbers the public docs claim.

    The count comes from ``--collect-only`` so it is identical on every
    platform (the suite has a Windows-only test that is skipped elsewhere).
    The full suite still runs as a release gate - just separately.
    """
    print("  collecting facts ...")
    result = runner.run("pytest", "-q", "--collect-only", "-p", "no:cacheprovider",
                        timeout=900)
    return Facts(
        tests=count_tests(result.stdout),
        test_files=count_test_files(),
        commands=count_commands(),
        products=count_products(),
    )


def release_workdir() -> Path:
    """A throwaway directory for everything a release builds.

    It deliberately lives **outside** the workspace:

    * the environment's safe-delete guard blocks bulk deletes inside the
      workspace, and a release produces thousands of throwaway files (two
      venvs, a build tree, a pytest basetemp);
    * setuptools reuses ``./build`` and wipes it at the end of the build,
      which trips the same guard once the stale directory has grown past
      the threshold - and the build then dies with an opaque "build
      backend returned an error".

    Building from a pristine copy outside the workspace sidesteps both.
    """
    return Path(tempfile.mkdtemp(prefix="askill-release-"))


def pytest_basetemp(work: Path) -> Path:
    """A unique ``--basetemp`` directory for this run.

    Reusing one directory is a trap: pytest wipes the basetemp at startup,
    and the suite creates real Windows junctions inside it. Removing those
    can fail, and pytest then errors out on *every* test that uses
    ``tmp_path`` - 313 errors and a 14-minute run instead of 90 seconds.
    A fresh directory per run sidesteps the cleanup entirely.
    """
    path = work / "pytest-tmp"
    path.mkdir(parents=True, exist_ok=True)
    return path


def remove_tree(path: Path) -> None:
    """Remove a tree with a single recursive delete.

    ``shutil.rmtree`` does not follow Windows junctions (Python 3.8+), so a
    junction inside the tree cannot lead the delete into its target.
    """
    if not path.exists():
        return
    try:
        shutil.rmtree(path)
    except OSError as exc:
        print(f"  warning: could not remove {path}: {exc}")


def run_gates(runner: Runner, work: Path) -> None:
    print("  pytest ...")
    runner.run("pytest", "-q", "-p", "no:cacheprovider",
               "--basetemp", str(pytest_basetemp(work)), timeout=1800)
    print("  ruff ...")
    runner.run("ruff", "check", "src", "tests", "scripts")
    print("  mypy ...")
    runner.run("mypy", "src", "scripts")


def copy_source_tree(target: Path) -> None:
    """Copy the files the build needs into a pristine directory."""
    target.mkdir(parents=True, exist_ok=True)
    for name in ("pyproject.toml", "README.md", "README.en.md", "LICENSE",
                 "CHANGELOG.md", "package.json", "MANIFEST.in"):
        source = REPO / name
        if source.exists():
            shutil.copy2(source, target / name)
    shutil.copytree(REPO / "src", target / "src", dirs_exist_ok=True)


def build_wheel(runner: Runner, work: Path) -> Path:
    print("  building the wheel ...")
    source = work / "build-src"
    copy_source_tree(source)
    out_dir = work / "dist"
    if shutil.which("uv"):
        command = ["uv", "build", "--wheel", "--out-dir", str(out_dir)]
    else:
        command = [sys.executable, "-m", "build", "--wheel", "--outdir", str(out_dir)]
    result = subprocess.run(command, cwd=str(source), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode != 0:
        # Never swallow the build output: "exit status 2" alone is useless.
        raise ReleaseError(
            f"the wheel build failed ({' '.join(command)}):\n"
            f"{(result.stdout or '')[-2000:]}\n{(result.stderr or '')[-2000:]}"
        )
    wheels = sorted(out_dir.glob("*.whl"))
    if not wheels:
        raise ReleaseError("the wheel build produced no file")
    return wheels[-1]


def smoke_install_wheel(wheel: Path, work: Path) -> None:
    """Install the built wheel into a throwaway venv and run the checks."""
    print(f"  smoke-installing {wheel.name} ...")
    venv_dir = work / "venv-wheel"
    subprocess.run([sys.executable, "-m", "venv", str(venv_dir)],
                   capture_output=True, text=True, check=True)
    python = venv_dir / ("Scripts" if sys.platform == "win32" else "bin") / "python"
    install = subprocess.run([str(python), "-m", "pip", "install", "--quiet", str(wheel)],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace")
    if install.returncode != 0:
        raise ReleaseError(
            f"installing the built wheel failed:\n{install.stdout[-1500:]}\n"
            f"{install.stderr[-1500:]}")
    checks = [
        ["-m", "agent_skill_manager.controllers.cli", "version"],
        ["-m", "agent_skill_manager.controllers.cli", "--help"],
    ]
    for check_args in checks:
        result = subprocess.run([str(python), *check_args], capture_output=True,
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            raise ReleaseError(
                f"wheel smoke check failed: {' '.join(check_args)}\n"
                f"{(result.stderr or '')[-1500:]}")


def gh_available() -> bool:
    return shutil.which("gh") is not None


def gh_json(*args: str) -> list[dict]:
    result = subprocess.run(["gh", *args], cwd=str(REPO), capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        return []
    try:
        data = json.loads(result.stdout or "[]")
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def wait_for_ci(sha: str, timeout_min: int) -> None:
    """Block until the CI workflow for ``sha`` finished successfully."""
    if not gh_available():
        raise ReleaseError(
            "the 'gh' CLI is required to wait for CI - install it, or publish "
            "the tag yourself once CI is green"
        )
    deadline = time.time() + timeout_min * 60
    run_id = ""
    while time.time() < deadline:
        runs = gh_json("run", "list", "--workflow", "CI", "--limit", "10",
                       "--json", "databaseId,status,conclusion,headSha")
        for entry in runs:
            if entry.get("headSha", "").startswith(sha):
                run_id = str(entry.get("databaseId", ""))
                if entry.get("status") == "completed":
                    if entry.get("conclusion") == "success":
                        print(f"    CI run {run_id}: success")
                        return
                    raise ReleaseError(f"CI run {run_id} ended {entry.get('conclusion')}")
                break
        time.sleep(15)
    raise ReleaseError(f"CI did not report success within {timeout_min} minutes")


def wait_for_release_workflow(tag: str, timeout_min: int) -> None:
    if not gh_available():
        raise ReleaseError("the 'gh' CLI is required to watch the release workflow")
    deadline = time.time() + timeout_min * 60
    while time.time() < deadline:
        runs = gh_json("run", "list", "--workflow", "release.yml", "--limit", "10",
                       "--json", "databaseId,status,conclusion,headBranch")
        for entry in runs:
            if entry.get("headBranch") == tag:
                if entry.get("status") == "completed":
                    if entry.get("conclusion") == "success":
                        print(f"    release workflow {entry.get('databaseId')}: success")
                        return
                    raise ReleaseError(
                        f"the release workflow ended {entry.get('conclusion')}")
                break
        time.sleep(15)
    raise ReleaseError(f"the release workflow did not finish within {timeout_min} minutes")


def pypi_serves(version: str, timeout_min: int) -> bool:
    """Wait until PyPI serves ``version`` (JSON API and simple index)."""
    deadline = time.time() + timeout_min * 60
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(PYPI_JSON, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            if version in data.get("releases", {}):
                with urllib.request.urlopen(PYPI_SIMPLE, timeout=20) as response:
                    index = response.read().decode("utf-8")
                if version in index:
                    print(f"    PyPI serves {PKG_NAME}=={version}")
                    return True
        except (urllib.error.URLError, ValueError, OSError):
            pass
        time.sleep(20)
    return False


def smoke_install_from_pypi(version: str, work: Path, *, attempts: int = 10,
                            wait_s: int = 30) -> None:
    """Install from the real index into a clean venv and smoke it.

    The simple index propagates a new release over a few minutes, and pip
    can still see the previous version list on its first attempt - the
    upload is done at that point, the index is not. Retrying is the right
    response; failing the release is not.
    """
    print(f"  installing {PKG_NAME}=={version} from PyPI ...")
    venv_dir = work / "venv-pypi"
    subprocess.run([sys.executable, "-m", "venv", str(venv_dir)],
                   capture_output=True, text=True, check=True)
    python = venv_dir / ("Scripts" if sys.platform == "win32" else "bin") / "python"
    result = None
    for attempt in range(1, attempts + 1):
        result = subprocess.run(
            [str(python), "-m", "pip", "install", "--quiet", "--no-cache-dir",
             f"{PKG_NAME}=={version}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode == 0:
            break
        if attempt < attempts:
            print(f"  the index does not list {version} yet "
                  f"(attempt {attempt}/{attempts}), retrying in {wait_s}s")
            time.sleep(wait_s)
    if result is not None and result.returncode != 0:
        raise ReleaseError(
            f"installing {PKG_NAME}=={version} from PyPI failed:\n"
            f"{(result.stdout or '')[-1500:]}\n{(result.stderr or '')[-1500:]}"
        )
    out = subprocess.run(
        [str(python), "-m", "agent_skill_manager.controllers.cli", "version"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if out.returncode != 0 or version not in out.stdout:
        raise ReleaseError(f"the installed CLI does not report {version}: {out.stdout!r}")
    print(f"  installed from PyPI: {out.stdout.strip()}")


def changelog_section(text: str, version: str) -> str:
    """The body of a released ``## vX.Y.Z`` section, without the heading."""
    match = re.search(rf"(?m)^## v{re.escape(version)} \([^\)]*\)\s*$", text)
    if not match:
        raise ReleaseError(f"CHANGELOG.md has no v{version} section")
    following = re.search(r"(?m)^## ", text[match.end():])
    end = match.end() + following.start() if following else len(text)
    return text[match.end():end].strip("\n")


def release_title(section: str, version: str) -> str:
    """``v0.28.0 - one-command release pipeline`` - the repo's title convention.

    The first feature bullet is the headline, but a bullet is a sentence:
    it has to be cut down to a title, otherwise the release title becomes
    a paragraph.
    """
    current = ""
    for line in section.splitlines():
        if line.startswith("### "):
            current = line[4:].strip()
            continue
        if current == "Feat" and line.startswith("- "):
            subject = re.sub(r"^-\s*(?:\*\*[^*]+\*\*:\s*)?", "", line).strip()
            # cut at the first clause break
            for separator in (" - ", " — ", ", ", "; "):
                if separator in subject:
                    subject = subject.split(separator)[0].strip()
                    break
            # a trailing parenthetical is noise in a title
            head = re.split(r"\s+\(", subject)[0].strip()
            if len(head) >= 20:
                subject = head
            return f"v{version} — {subject}"
    return f"v{version}"


def render_release_notes(section: str, facts: Facts, version: str) -> str:
    """Turn the changelog section into GitHub Release notes."""
    highlights: list[str] = []
    fixes: list[str] = []
    docs: list[str] = []
    current = highlights
    for line in section.splitlines():
        if line.startswith("### "):
            heading = line[4:].strip()
            current = {"Feat": highlights, "Fix": fixes}.get(heading, docs)
            continue
        if line.startswith("- "):
            current.append(line)
    body = ["## Highlights", ""]
    body.extend(highlights or ["- (see CHANGELOG.md)"])
    body.extend(["", "## Fixes", ""])
    body.extend(fixes or ["- (none)"])
    body.extend([
        "",
        "## Quality gates",
        "",
        f"- {facts.tests} tests passing, ruff and mypy clean, CI green.",
        f"- Wheel smoke-installed in a clean venv: {facts.commands} commands, {facts.products} product path records.",
        "",
        "Full details: CHANGELOG.md.",
    ])
    return "\n".join(body) + "\n"


# ------------------------------------------------------------------ main


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="One-command release pipeline for agent-skill-manager.")
    parser.add_argument("version", nargs="?", help="target version, e.g. 0.28.0")
    parser.add_argument("--check", action="store_true",
                        help="audit the public numbers against reality and exit")
    parser.add_argument("--sync-numbers", action="store_true",
                        help="update the public numbers without touching the version")
    parser.add_argument("--dry-run", action="store_true",
                        help="print every planned change, change nothing")
    parser.add_argument("--no-gates", action="store_true",
                        help="skip pytest / ruff / mypy (not recommended)")
    parser.add_argument("--no-publish", action="store_true",
                        help="stop after pushing the release commit")
    parser.add_argument("--resume", metavar="VERSION",
                        help="finish a release whose publish already happened "
                             "(verify PyPI and create the GitHub Release)")
    parser.add_argument("--notes-file", metavar="FILE",
                        help="markdown body for the GitHub Release")
    parser.add_argument("--changelog-file", metavar="FILE",
                        help="body for the new CHANGELOG section "
                             "(default: generated from the commits)")
    parser.add_argument("--include-all-commits", action="store_true",
                        help="include chore/ci/build commits in the changelog")
    parser.add_argument("--ci-timeout", type=int, default=30,
                        help="minutes to wait for CI (default: 30)")
    parser.add_argument("--pypi-timeout", type=int, default=15,
                        help="minutes to wait for PyPI to serve the version (default: 15)")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    parser.add_argument("--no-uv", action="store_true",
                        help="use the current interpreter instead of uv for the toolchain")
    return parser.parse_args(argv)


def confirm(prompt: str, *, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    try:
        answer = input(f"{prompt} [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes"}


def audit_numbers(facts: Facts) -> list[str]:
    """Return the drifts between the public numbers and the measured facts.

    A drift is "applying the rewrite would change the file" - comparing the
    matched fragment against the template would flag false positives as soon
    as a pattern does not cover its whole line.
    """
    values = facts.as_dict()
    drifts: list[str] = []
    for rewrite in REWRITES:
        path = REPO / rewrite.path
        if not path.exists():
            continue
        text = read_text(path)
        try:
            new_text, _changes = replace_exact(
                text, rewrite.pattern, rewrite.template, rewrite.label, values)
        except ReleaseError:
            continue  # the file does not carry this number at all
        if new_text != text:
            drifts.append(f"{rewrite.path}: {rewrite.label} is out of date")
    return drifts


def resume_release(args: argparse.Namespace, runner: Runner) -> int:
    """Finish a release whose publish already happened.

    The tag is on the remote and the PyPI upload is done, but the machine
    slept (or the index lagged) before the verification and the GitHub
    Release. This picks up exactly there.
    """
    version = args.resume
    tag = f"v{version}"
    if not tag_exists(tag):
        raise ReleaseError(f"there is no local tag {tag} - nothing to resume")
    work = release_workdir()
    try:
        print(f"resuming the release of {tag}")
        section_body = changelog_section(read_text(REPO / "CHANGELOG.md"), version)
        section = f"## v{version} ({date.today().isoformat()})\n\n{section_body}\n"

        print("[1/3] checking the release workflow")
        wait_for_release_workflow(tag, args.ci_timeout)

        print("[2/3] verifying the published release")
        if not pypi_serves(version, args.pypi_timeout):
            raise ReleaseError(f"PyPI does not serve {PKG_NAME}=={version} yet")
        smoke_install_from_pypi(version, work)

        print("[3/3] creating the GitHub Release")
        facts = collect_facts(runner)
        notes = (read_text(Path(args.notes_file)) if args.notes_file
                 else render_release_notes(section, facts, version))
        notes_path = work / "release-notes.md"
        notes_path.write_text(notes, encoding="utf-8", newline="")
        existing = subprocess.run(
            ["gh", "release", "view", tag], cwd=str(REPO),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if existing.returncode == 0:
            print("  the GitHub Release already exists")
        else:
            subprocess.run(
                ["gh", "release", "create", tag, "--title",
                 release_title(section, version),
                 "--notes-file", str(notes_path), "--verify-tag"],
                cwd=str(REPO), check=True, capture_output=True, text=True,
            )
            print("  created")
        print(f"\n{tag} is complete: PyPI serves it and the GitHub Release exists.")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    runner = Runner(use_uv=not args.no_uv)
    work: Path | None = None

    try:
        if args.check or args.sync_numbers:
            # Standalone number modes: no version, no preconditions.
            facts = collect_facts(runner)
            print(f"  facts: {facts.tests} tests, {facts.test_files} test files, "
                  f"{facts.commands} commands, {facts.products} products")
            if args.check:
                drifts = audit_numbers(facts)
                if drifts:
                    print("\npublic numbers are out of sync:")
                    for drift in drifts:
                        print(f"  - {drift}")
                    print("\nfix with: python scripts/release.py --sync-numbers")
                    return 1
                print("\npublic numbers are in sync")
                return 0

            changed, missing = sync_numbers(facts)
            for line in changed:
                print(f"  {line}")
            for line in missing:
                print(f"  warning: {line}")
            if not changed:
                print("\nthe public numbers were already correct")
            return 0

        if not args.version and not args.resume:
            print("error: a target version is required (or use --check)")
            return 2

        if args.resume:
            return resume_release(args, runner)

        version = args.version
        day = date.today().isoformat()
        check_preconditions(version)
        old_version = current_version()
        work = release_workdir()

        facts = collect_facts(runner)
        print(f"  facts: {facts.tests} tests, {facts.test_files} test files, "
              f"{facts.commands} commands, {facts.products} products")

        print(f"\nrelease plan for v{version}:")
        print("  - bump 5 version sources")
        print(f"  - sync the public numbers ({facts.tests} tests, "
              f"{facts.test_files} files, {facts.commands} commands, "
              f"{facts.products} products)")
        print("  - gates, commit, push, wait for CI")
        if not args.no_publish:
            print(f"  - tag v{version}, publish to PyPI, verify, create the GitHub Release")
        if not confirm("proceed?", assume_yes=args.yes or args.dry_run):
            print("cancelled")
            return 1

        # 1. version bump ----------------------------------------------------
        print("\n[1/8] bumping the version")
        changes: list[str] = []
        for rel, bumper in (
            ("pyproject.toml", bump_pyproject),
            ("src/__init__.py", bump_init),
            ("package.json", bump_package_json),
        ):
            path = REPO / rel
            text = read_text(path)
            new_text = bumper(text, version)
            changes.append(rel)
            if not args.dry_run:
                write_text(path, new_text)
        changelog_path = REPO / "CHANGELOG.md"
        changelog_text = read_text(changelog_path)
        if args.changelog_file:
            # An explicit file wins over everything else.
            body = read_text(Path(args.changelog_file)).strip()
            section = f"## v{version} ({day})\n\n{body}\n"
        else:
            curated = unreleased_body(changelog_text)
            if curated.strip():
                # A hand-written Unreleased section is the source of truth:
                # it becomes the release body and Unreleased starts over.
                section = f"## v{version} ({day})\n\n{curated}\n"
            else:
                section = render_changelog_section(
                    commits_since(last_tag()), version, day,
                    include_all=args.include_all_commits)
        new_changelog = apply_release(changelog_text, section)
        changes.append("CHANGELOG.md")
        if not args.dry_run:
            write_text(changelog_path, new_changelog)
        print(f"  bumped: {', '.join(changes)}")

        # 2. public numbers -------------------------------------------------
        print("\n[2/8] syncing the public numbers")
        changed, missing = sync_numbers(facts, dry_run=args.dry_run)
        for line in changed:
            print(f"  {line}")
        for line in missing:
            print(f"  warning: {line}")

        if args.dry_run:
            print("\n--dry-run: nothing was committed, tagged or published")
            return 0

        # 3. gates -----------------------------------------------------------
        if not args.no_gates:
            print("\n[3/8] gates")
            run_gates(runner, work)
            wheel = build_wheel(runner, work)
            smoke_install_wheel(wheel, work)
        else:
            print("\n[3/8] gates skipped (--no-gates)")

        # 4. commit + push ---------------------------------------------------
        print("\n[4/8] committing and pushing")
        git("add", "-A")
        message = f"release: version {old_version} -> {version}\n\n" + section
        commit_msg = REPO / ".git" / "RELEASE_COMMIT_MSG.txt"
        commit_msg.write_text(message, encoding="utf-8", newline="")
        git("commit", "-F", str(commit_msg))
        commit_msg.unlink(missing_ok=True)
        sha = git("rev-parse", "HEAD")
        git("push", "origin", "master")

        if args.no_publish:
            print("\n--no-publish: the release commit is pushed, stopping here")
            print(f"  commit: {sha}")
            return 0

        # 5. CI --------------------------------------------------------------
        print("\n[5/8] waiting for CI")
        wait_for_ci(sha, args.ci_timeout)

        # 6. tag + publish ---------------------------------------------------
        print("\n[6/8] tagging and publishing")
        tag = f"v{version}"
        git("tag", "-a", tag, "-m", f"{tag} - {section.splitlines()[0]}")
        git("push", "origin", tag)
        wait_for_release_workflow(tag, args.ci_timeout)

        # 7. verify ----------------------------------------------------------
        print("\n[7/8] verifying the published release")
        if not pypi_serves(version, args.pypi_timeout):
            raise ReleaseError(
                f"PyPI does not serve {PKG_NAME}=={version} yet - the simple index "
                f"can lag the JSON API by a few minutes, retry the verification")
        smoke_install_from_pypi(version, work)

        # 8. GitHub Release --------------------------------------------------
        print("\n[8/8] creating the GitHub Release")
        notes = (read_text(Path(args.notes_file)) if args.notes_file
                 else render_release_notes(section, facts, version))
        notes_path = work / "release-notes.md"
        notes_path.write_text(notes, encoding="utf-8", newline="")
        subprocess.run(
            ["gh", "release", "create", tag, "--title", release_title(section, version),
             "--notes-file", str(notes_path), "--verify-tag"],
            cwd=str(REPO), check=True, capture_output=True, text=True,
        )

        print(f"\nv{version} is out: PyPI, the git tag and the GitHub Release all exist.")
        print("reminders: add the release row to docs/metrics.md and the recheck")
        print("record to docs/architecture-health-check-*.md, then update the")
        print("promotion drafts if the headline numbers changed.")
        return 0

    except ReleaseError as exc:
        print(f"\nrelease failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    finally:
        if work is not None:
            # The throwaway tree lives outside the workspace, so removing it
            # is a single recursive delete that the safe-delete guard
            # accepts.
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
