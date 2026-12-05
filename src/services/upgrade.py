"""Self-upgrade for the skillshuttle CLI (v0.29.0; dual-name since v0.32.0).

``skillshuttle upgrade`` upgrades the installed ``skillshuttle`` distribution:
compare the running version against PyPI, then let pip do the actual file
replacement in the same interpreter (``sys.executable -m pip``) - the tool
never replaces its own files, pip does.

The package was renamed in v0.32.0 (``cn-skill-sync`` -> ``skillshuttle``);
``askill`` stays as a legacy alias entry point.  Machines still running the
old distribution get a rename-migration hint instead of an in-place upgrade,
which would leave the two distributions fighting over the same console
scripts.

Install modes and how the command reacts (PEP 610 ``direct_url.json``):

- **pip** (normal venv/system install): ``sys.executable -m pip install
  --upgrade skillshuttle`` runs as a subprocess and streams its result.
- **editable** (``dir_info.editable``): refused - the source checkout *is*
  the running code, so ``git pull`` is the upgrade.  ``--check`` still
  compares against PyPI.
- **no pip in the environment** (uv tool venvs ship without pip): reported
  with the matching command (``uv tool upgrade skillshuttle``) when uv is
  on PATH, otherwise a reinstall hint.

Windows note: the running ``skillshuttle.exe`` / ``askill.exe`` launcher is
file-locked while pip replaces it; pip >= 21.1 renames in-use executables
so the upgrade goes through.  Should it still fail, close other running
processes and retry.  The running process keeps the old code until it
exits either way.
"""
from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request

DIST_NAME = "skillshuttle"
LEGACY_DIST_NAME = "cn-skill-sync"  # package name before the v0.32.0 rename
PYPI_JSON_URL = f"https://pypi.org/pypi/{DIST_NAME}/json"
USER_AGENT = "skillshuttle (+https://github.com/yxdwind/skillshuttle)"
REQUEST_TIMEOUT_S = 8.0
CHANGELOG_URL = "https://github.com/yxdwind/skillshuttle/blob/master/CHANGELOG.md"
MIGRATION_HINT = (
    f"{LEGACY_DIST_NAME} was renamed to {DIST_NAME} (v0.32.0) - migrate with "
    f"`pip uninstall {LEGACY_DIST_NAME}` then `pip install {DIST_NAME}`; "
    "the `askill` command keeps working as an alias"
)


class UpgradeError(RuntimeError):
    """Version check or upgrade could not be completed."""


# ---------------------------------------------------------------- compare

def parse_version(version: str) -> tuple:
    """Numeric-dot version key: ``0.28.2`` -> ``((0,''),(28,''),(2,''))``.

    Each segment splits into (int, suffix) so ``0.28.10`` sorts after
    ``0.28.9``; a segment without a leading number (or a bare non-numeric
    version) sorts first via ``-1``.  Suffixes compare lexically, so
    ``0.29.0rc1`` sorts above ``0.29.0`` - not SemVer-correct, but the
    release flow never publishes pre-releases and the comparison is only
    used to answer "is PyPI newer than what I run".
    """
    parts = []
    for segment in str(version).strip().split("."):
        match = re.match(r"^(\d+)(.*)$", segment)
        if match:
            parts.append((int(match.group(1)), match.group(2)))
        else:
            parts.append((-1, segment))
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    """True when *latest* sorts strictly greater than *current*."""
    return parse_version(latest) > parse_version(current)


# ---------------------------------------------------------------- install mode

def installed_version() -> str | None:
    """Version of the installed distribution; ``None`` when not installed.

    Looks for the canonical ``skillshuttle`` first, then the pre-rename
    legacy ``cn-skill-sync``.
    """
    for candidate in (DIST_NAME, LEGACY_DIST_NAME):
        try:
            return importlib.metadata.version(candidate)
        except importlib.metadata.PackageNotFoundError:
            continue
    return None


def installed_dist_name() -> str | None:
    """Which distribution provides the running code, canonical or legacy."""
    for candidate in (DIST_NAME, LEGACY_DIST_NAME):
        try:
            importlib.metadata.distribution(candidate)
            return candidate
        except importlib.metadata.PackageNotFoundError:
            continue
    return None


def _pkg_version() -> str | None:
    """The running package's own ``__version__`` constant.

    For editable installs the dist metadata (below) is frozen at install
    time and does not follow pyproject bumps, so the source constant is
    the only honest version for a checkout.
    """
    try:
        from .. import __version__
    except Exception:
        return None
    return __version__


def detect_install_mode() -> dict:
    """Classify how the running skillshuttle was installed.

    Returns ``{"mode", "version", "dist"}`` with ``mode`` one of:

    - ``"editable"`` - PEP 660 editable install (source checkout)
    - ``"pip"``      - normal pip install; ``python -m pip`` is available
    - ``"no-pip"``   - environment without the pip module (uv tool venvs)
    - ``"missing"``  - neither distribution is installed

    ``dist`` carries the distribution name that was found (``skillshuttle``
    or the legacy ``cn-skill-sync``), or ``None``.
    """
    dist_name = installed_dist_name()
    if dist_name is None:
        return {"mode": "missing", "version": None, "dist": None}
    dist = importlib.metadata.distribution(dist_name)

    raw = dist.read_text("direct_url.json")
    direct: dict = {}
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                direct = parsed
        except ValueError:
            pass
    version: str = dist.version
    if direct.get("dir_info", {}).get("editable"):
        return {"mode": "editable", "version": _pkg_version() or version, "dist": dist_name}
    if importlib.util.find_spec("pip") is None:
        return {"mode": "no-pip", "version": version, "dist": dist_name}
    return {"mode": "pip", "version": version, "dist": dist_name}


# ---------------------------------------------------------------- PyPI

def fetch_latest_version(timeout: float = REQUEST_TIMEOUT_S) -> str:
    """Latest published version from the PyPI JSON API.

    Honours the ambient proxy environment (urllib default behaviour); git
    config proxies are *not* consulted - pip does not see them either.
    Raises :class:`UpgradeError` so callers never mistake a network failure
    for "already up to date".
    """
    request = urllib.request.Request(
        PYPI_JSON_URL,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise UpgradeError(f"PyPI unreachable: {exc}") from exc
    version = data.get("info", {}).get("version") if isinstance(data, dict) else None
    if not version:
        raise UpgradeError("PyPI response carried no version field")
    return str(version)


# ---------------------------------------------------------------- upgrade

def build_pip_command(python: str = sys.executable) -> list[str]:
    """The pip invocation that upgrades this distribution in-place."""
    return [python, "-m", "pip", "install", "--upgrade", DIST_NAME]


def run_pip_upgrade() -> subprocess.CompletedProcess[str]:
    """Run the pip upgrade as a subprocess and capture its output."""
    return subprocess.run(
        build_pip_command(), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )


def uv_on_path() -> bool:
    """Whether ``uv`` is available for the no-pip fallback hint."""
    import shutil
    return shutil.which("uv") is not None
