<div align="center">

<img src="docs/logo.png" alt="Skillshuttle logo" width="140"/>

# Skillshuttle

[English](README.en.md) | [简体中文](README.md)

> **Three names unified as skillshuttle since v1.0.0**: the PyPI package, the GitHub repo and the CLI command now share one name (`askill` stays as a permanent alias). The package was `cn-skill-sync` before (frozen at v0.31.0) and the repo was `agent-skill-manager` (old links 301-redirect).
>
> ⚠️ **Do not `pip install askill`** — the `askill` package on PyPI is an unrelated project. Install with `pip install skillshuttle`; the command is `skillshuttle` (the `askill` alias also works).
> 📦 **Upgrading from 0.x**: full guide at [docs/upgrade-to-1.0.md](docs/upgrade-to-1.0.md) (TL;DR: `pip uninstall cn-skill-sync` → `pip install skillshuttle`, zero data loss).

[![CI](https://github.com/yxdwind/skillshuttle/actions/workflows/ci.yml/badge.svg)](https://github.com/yxdwind/skillshuttle/actions/workflows/ci.yml) [![Tests](https://img.shields.io/badge/Tests-532-22c55e)](tests/)
[![skills.sh](https://skills.sh/b/yxdwind/skillshuttle)](https://skills.sh/yxdwind/skillshuttle)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-0078D4?logo=linux&logoColor=white)](https://github.com/yxdwind/skillshuttle)
[![License](https://img.shields.io/badge/License-MIT-22c55e?logo=opensourceinitiative&logoColor=white)](LICENSE)
[![Products](https://img.shields.io/badge/Products-14%20supported-8b5cf6)](#supported-products)

**Write once, sync everywhere** — Cross-platform skill management for 14 domestic Chinese AI agent products (declarative list in `src/config/products.py`; reproduce with `skillshuttle products`).

[Install](#install) · [Usage](#usage) · [How It Compares](#how-it-compares) · [Security Audit](#security-audit) · [Architecture](#architecture)

</div>

---

## The Problem

Every Chinese AI agent product keeps its skills in its own directory. Developing one skill means manually copying it to every product:

```
~/.openclaw-autoclaw/skills/my-skill/  <- AutoClaw2
~/.config/agents/skills/my-skill/     <- Kimi
~/.workbuddy/skills/my-skill/         <- WorkBuddy
~/.trae-cn/skills/my-skill/           <- Trae CN
~/.codebuddy/skills/my-skill/         <- CodeBuddy
~/.comate/skills/my-skill/            <- Comate
~/.qoder-cn/skills/my-skill/          <- Qoder CN
... and again, every time you change it
```

**skillshuttle** solves this with a central repository + one-command distribution: edit once, sync everywhere.

## Supported Products (14)

| Product | Company | macOS Path | Windows Path | Linux Path | Sync Method |
|---------|---------|-----------|--------------|------------|-------------|
| AutoClaw2 | Zhipu | `~/.openclaw-autoclaw/skills/` | `%USERPROFILE%\.openclaw-autoclaw\skills\` | same as macOS | symlink/junction |
| Kimi Code CLI | Moonshot AI | `~/.config/agents/skills/` | `%USERPROFILE%\.config\agents\skills\` | same as macOS | symlink/junction |
| MiniMax Code | MiniMax | `~/.agents/skills/` | `%USERPROFILE%\.agents\skills\` | same as macOS | native |
| WorkBuddy | Tencent | `~/.workbuddy/skills/` | `%USERPROFILE%\.workbuddy\skills\` | — | symlink + settings.json |
| Trae | ByteDance | `~/.trae/skills/` | `%USERPROFILE%\.trae\skills\` | — | symlink/junction |
| Trae CN | ByteDance | `~/.trae-cn/skills/` (IDE and SOLO modes share it; SOLO Agent merged into the unified Agent) | `%USERPROFILE%\.trae-cn\skills\` | — | symlink/junction |
| DuMate | Baidu | App-managed | App-managed | App-managed (.zip pack works) | pack .zip upload |
| CodeBuddy | Tencent | `~/.codebuddy/skills/` | `%USERPROFILE%\.codebuddy\skills\` | same as macOS | symlink + settings.json |
| Comate / Wenxin Kuaima | Baidu | `~/.comate/skills/` | `%USERPROFILE%\.comate\skills\` | same as macOS | symlink/junction |
| Qoder CN | Alibaba | `~/.qoder-cn/skills/` (IDE and CLI forms share it) | `%USERPROFILE%\.qoder-cn\skills\` | — | symlink/junction |
| QwenWork / 千问办公 | Alibaba | `~/.qwenworkcn/skills/` | `%USERPROFILE%\.qwenworkcn\skills\` | — | symlink/junction |
| Qwen Code | Alibaba | `~/.qwen/skills/` | `%USERPROFILE%\.qwen\skills\` | same as macOS | symlink/junction |
| DoubaoWork | ByteDance | `~/.super_doubao/super-doubao-runtime/workspace/.user_skills/` | `%LOCALAPPDATA%\DoubaoWork\User Data\Default\.doubaowork\agent_mode\workspace\.user_skills\` | — | symlink/junction |
| ZCode | ZCode | `~/.zcode/skills/` | `%USERPROFILE%\.zcode\skills\` | same as macOS | symlink/junction |

> **Linux support (v0.10.0)**: CLI-based products (AutoClaw2, Kimi Code CLI, MiniMax Code, CodeBuddy, Comate, Qwen Code, ZCode) use the same dotdir convention + native symlinks on Linux; DuMate's .zip pack works everywhere. Desktop/IDE apps without a Linux build are skipped automatically (`skillshuttle products` shows N/A) - add a `linux_path` when a build ships.

> **Full capability matrix (v0.13.0)**: the per-product audit of paths / sync methods / settings switches / frontmatter requirements / command support lives in [docs/product-matrix.md](docs/product-matrix.md).

## How It Works

![Architecture](docs/architecture.svg)

**Core design**: the central repository `~/.agents/skills/` is the single source of truth. Skills are distributed to all products via symlinks (macOS/Linux) or junctions (Windows). For DuMate, which does not expose a filesystem, skills are packed as .zip for manual upload. QwenWork and DoubaoWork are synced the same way via junctions.

- **Windows**: junction via `mklink /J`, no admin rights needed
- **macOS / Linux**: symlink via `ln -s`
- **Automatic fallback**: falls back to copying if link creation fails
- **Conflict protection (v0.13.0)**: if a product's skills dir already holds a same-named *real* directory that differs from the central repo, sync skips it with a warning (`--force` overrides) - your hand-maintained skills are never silently clobbered
- **Zero dependencies**: Python standard library only

![Demo](docs/demo.gif)

## How It Compares

Another CLI on PyPI named `agent-skill-manager` (command `sm`) targets international agents such as Claude Code, Cursor and Windsurf. This project differs in both coverage and sync model:

| Dimension | skillshuttle |
|-----------|------------------------|
| Product coverage | 14 domestic Chinese agents (cohort: `skillshuttle products`): Tencent CodeBuddy / WorkBuddy, Baidu Comate / DuMate, Alibaba QwenWork / Qoder CN, ByteDance DoubaoWork / Trae (CN variants), MiniMax, Kimi, Zhipu AutoClaw2, ZCode |
| Sync model | One central repository `~/.agents/skills/` as the single source of truth; product directories hold junctions / symlinks to it — one copy on disk, edit once and every product sees it |
| Live sync | `skillshuttle watch` idles on native OS file events and periodically reconciles, re-creating product-side links that went missing (v0.19.0) |
| Network | Offline-first: install, sync and audit all run locally; only fetching a new skill from GitHub touches the network |
| Security | Static audit on every install (prompt injection / dangerous code / secrets / binaries); scaffold prefills per-product frontmatter |
| Cross-platform | Windows junctions (no admin rights) / macOS / Linux symlinks behind one set of semantics |
| Team / multi-machine | `skillshuttle bundle` exports a commit-ready manifest; `install --manifest` aligns a machine with zero server |

Full competitive teardown (8 peer projects, mechanisms borrowed and declined) lives in [docs/competitive-research-2026-11.md](docs/competitive-research-2026-11.md).

In one sentence: the other tool's main scenario is **discovering, downloading and deploying skills from GitHub**; skillshuttle's main scenario is **maintaining one local central repo and keeping 14 domestic products in sync live** — installing from GitHub is just one entry point.

## Install

**Naming** (PyPI package ≠ repo name ≠ command name, plus a name collision on PyPI):

| Concept | Value | Note |
|---------|-------|------|
| GitHub repo | `yxdwind/skillshuttle` | source |
| PyPI package | `skillshuttle` (since v1.0.0; `cn-skill-sync` before) | `pip install skillshuttle` |
| Python package | `agent_skill_manager` | maps to `src/`, used for imports |
| CLI command | `skillshuttle` (alias: `askill`, both entry points install) | available after install; **an unrelated package named `askill` also exists on PyPI** |
| Same-name PyPI package | `agent-skill-manager` (`sm`) | a different, dormant international project |

```bash
# Install from PyPI (recommended)
pip install skillshuttle

# Development install
cd skillshuttle
pip install -e .

# If pip hits TLS certificate issues
python -m pip install -e . --no-build-isolation
```

After installation, the `skillshuttle` command is available globally.

You can also install ready-to-use skills from the official skills repo through
the `npx skills` ecosystem:

```bash
npx skills add yxdwind/skills@skill-doctor
npx skills add yxdwind/skills@sync-troubleshoot
```

> The root `SKILL.md` of `yxdwind/skillshuttle` is a **meta skill** that
> tells an agent this tool exists — it is not a day-to-day capability. For
> agent-driven skill management, install [`askill-ops`](https://github.com/yxdwind/skills):
> `skillshuttle install yxdwind/skills@askill-ops`.

## Usage

```bash
# Show installation status across products (with security audit score column)
skillshuttle status

# Sync all skills to all products
skillshuttle sync

# Sync a specific skill
skillshuttle sync my-skill

# v0.13.0 conflict protection: a same-named real directory (not a link) in a
# product's skills dir is never silently overwritten - sync skips it with a
# hint. Pass --force once you have confirmed the overwrite.
skillshuttle sync my-skill --force

# v0.17.0 settings.json lock warning: if the target product's IDE is running and
# holds settings.json open (common on Windows, raised as WinError 5 / Access Denied),
# the link is still created but sync now prints a prominent aggregated warning at the
# end listing the "linked but NOT enabled" products and what to do
# (close/restart that IDE, then re-run skillshuttle sync to actually enable the skill).

# List all skills in the central repository (with audit scores)
skillshuttle list

# Install a skill (local path / GitHub URL / skills.sh shorthand)
# since v0.12.0: spec + security checks run by default, risky/dangerous warns loudly
# since v0.13.0: also checks per-product frontmatter requirements (e.g. QwenWork needs description_zh)
skillshuttle install /path/to/skill-folder
skillshuttle install --sync /path/to/skill-folder          # auto-sync after install
skillshuttle install --audit /path/to/skill-folder         # print the full audit report
skillshuttle install --no-audit /path/to/skill-folder      # skip the default checks
skillshuttle install --sync --audit <github-url>           # sync + full audit together

# skills.sh ecosystem shorthand (v0.11.0, same syntax as npx skills)
skillshuttle search pdf                                    # search the skills.sh registry
skillshuttle search pdf --install 1                        # search and install result #1
skillshuttle install anthropics/skills                     # owner/repo shorthand
skillshuttle install anthropics/skills@pdf                 # one skill inside a repo
skillshuttle install https://skills.sh/anthropics/skills/pdf   # skills.sh page URL

# Multiple GitHub URL formats are supported (default branch auto-detected)
skillshuttle install --sync https://github.com/user/repo                                # repo root SKILL.md
skillshuttle install --sync https://github.com/user/repo/tree/main/my-skill             # subdirectory on a branch
skillshuttle install --sync https://github.com/user/repo/blob/main/my-skill/SKILL.md    # direct SKILL.md link

# Adopt skills from one platform into the central repo and sync everywhere
skillshuttle adopt autoclaw my-skill                       # adopt one skill from AutoClaw
skillshuttle adopt kimi                                    # adopt all skills from Kimi
skillshuttle adopt --undo my-skill                     # undo auto-adopt (keeps the source directory)

# Static security audit: prompt injection / dangerous code / secrets / binaries
skillshuttle audit                                         # audit all skills
skillshuttle audit my-skill                                # audit one skill

# Live watch: auto-sync on every skill change (event-driven since v0.10.0)
skillshuttle watch                                         # watch ~/.agents/skills/ (native fs events)
skillshuttle watch --interval 5                            # fallback poll interval (s)
skillshuttle watch --auto-adopt                       # opt-in: import new product-side skills

# Skill upgrades: GitHub-origin tracking + one-command update (v0.8.0)
skillshuttle update --check                                # list available updates
skillshuttle update my-skill                               # update one skill & sync
skillshuttle update                                        # update all tracked skills

# Remove a skill from all products
skillshuttle remove my-skill

# Pack a skill as .zip for DuMate
skillshuttle pack my-skill

# Create & publish (v0.15.0): scaffold + one-command publish back to GitHub
skillshuttle new my-skill --target qwenwork              # scaffold: frontmatter prefilled per product
skillshuttle publish my-skill --repo owner/name          # gates + dry run (--push to publish)

# Drift detection (v0.16.0): product-dir skills diverging from central (new / differs)
skillshuttle drift [product]

# Team / multi-machine manifest sync (v0.21.0): export the local list as a
# commit-ready JSON; teammates align with one command
skillshuttle bundle
skillshuttle bundle --external-only         # only reproducible remote sources
skillshuttle install --manifest askill-manifest.json

# Attention-budget audit (v0.21.0): context cost of every skill description
skillshuttle audit --residency
skillshuttle audit --overlap                # deterministic lexical overlap ranking

# CI gates: GitHub Actions annotations + grade-based failure
skillshuttle verify --format github
skillshuttle audit --format github --fail-on D,F
# Ready-to-copy workflow: docs/examples/skill-gate.yml

# Try before you install (v0.22.0): print SKILL.md to stdout, borrow the full
# folder to a temp path, or list what a repo offers; local dirs supported
# since v0.25.0
skillshuttle get owner/repo@skill | <local-dir> [--dir | --list]

# Install from a local zip/.skill archive (v0.22.0, DuMate round-trip)
skillshuttle install path/to/skill.zip

# Environment & repo health check (v0.23.0): git, proxy reachability, central
# repo, broken links, drift, settings locks - one command, --json for reports
skillshuttle doctor [--json]
skillshuttle doctor --fix                  # read-only repair plan (dry-run)
skillshuttle doctor --fix --apply          # execute only sync / sync --gc repairs

# Per-product targeting (v0.24.0): sync only the named products (shorts
# from `skillshuttle products`)
skillshuttle sync [skill] --only autoclaw2 kimi
skillshuttle install <source> --sync --only autoclaw2

# Snapshot & rollback (v0.24.0): update snapshots the outgoing version
# automatically; one command restores it
skillshuttle rollback <skill> [--list]

# Dead-link cleanup (v0.25.0): remove product-side links whose target is
# gone (doctor names them for you)
skillshuttle sync --gc

# Self-upgrade (v0.29.0): upgrade the skillshuttle CLI itself (pip/uv managed;
# compares against PyPI, then lets pip do the replacement)
skillshuttle upgrade [--check]

# Uninstall cleanup: drop the links skillshuttle left in the product
# directories (your own skills and the central repo are kept)
skillshuttle uninstall [--dry-run] [--yes]

# List all supported products
skillshuttle products

# Export the full cross-platform declaration as JSON (portable paths,
# no absolute home dirs) for upstream agents.md contributions
skillshuttle products --json --paths
```

**Exit codes (since v0.16.0)**: `0` success (incl. dry runs / empty results) - `1` operational failure (install/verify/publish could not do its job) - `2` usage error. Scripts can rely on exit codes, paired with `--json` for fully machine-readable output.

### Typical Workflow

```
1. skillshuttle status          <- check installation status
2. edit ~/.agents/skills/my-skill/SKILL.md
3. skillshuttle sync my-skill   <- distribute to all 14 products
4. skillshuttle pack my-skill   <- .zip for DuMate
```

### Create & Publish (v0.15.0)

```
1. skillshuttle new my-skill --target qwenwork      # scaffold: frontmatter prefilled per product
2. skillshuttle publish my-skill --repo owner/name  # gates + dry run (--push to publish)
```

Published skills are installable via `skillshuttle install owner/repo@skill` and `npx skills add`; skills.sh lists and ranks them automatically as installs happen. Live example: the official skills repo [yxdwind/skills](https://github.com/yxdwind/skills) (skill-doctor / sync-troubleshoot, install with `skillshuttle install yxdwind/skills@skill-doctor`).

## Project Structure

```
skillshuttle/
├── pyproject.toml              # PEP 621 project config
├── setup.py                    # setuptools compatibility entry
├── docs/
│   ├── architecture.svg        # architecture diagram
│   ├── demo.gif                # animated terminal demo
│   ├── social-preview.png      # social share card (GitHub social preview)
│   ├── product-paths.md        # per-product path reference
│   └── product-matrix.md       # product capability matrix (v0.13.0 baseline)
├── src/                        # package root (mapped as agent_skill_manager)
│   ├── __init__.py / __main__.py
│   ├── config/products.py      # 14 product definitions (paths / sync method /
│   │                           # settings / shared dirs / frontmatter needs, declarative)
│   ├── controllers/cli.py      # CLI commands (23 commands)
│   ├── models/                 # TypedDict data shapes
│   ├── services/               # business logic (sync / audit / watch / sources
│   │                           #             / registry / spec / welcome (first-run))
│   └── utils/                  # filesystem.py (cross-platform file ops)
│                               # watcher.py (native fs events: inotify/kqueue/ReadDirectoryChangesW)
├── .github/ISSUE_TEMPLATE/     # new-product support request (user files it, supported within a week)
└── tests/                      # 532 tests (38 files, excerpt below)
    ├── test_products.py
    ├── test_utils.py
    ├── test_core.py
    ├── test_adopt.py
    ├── test_security.py
    ├── test_cli.py
    ├── test_cli_flags.py
    ├── test_drift.py
    ├── test_new.py
    ├── test_publish.py
    ├── test_watch.py
    ├── test_watcher.py
    ├── test_welcome.py         # first-run banner (once only / silent in quiet+json)
    ├── test_registry.py
    ├── test_spec.py
    └── test_matrix.py          # cross-product consistency regression lock (v0.13.0)
```

## Watch & Update (v0.8.0 / v0.10.0)

### skillshuttle watch — save and it's synced (event-driven since v0.10.0)

`skillshuttle watch` keeps watching the central repository, idling on **native OS file events** with zero third-party dependencies:

- **Event-driven**: inotify on Linux, kqueue on macOS, ReadDirectoryChangesW on Windows (all stdlib ctypes/select); saves are sensed instantly - ~0.4s observed latency including debounce, no more fixed 3s polling
- **Debounced**: the multiple syscalls behind one editor save collapse into a single sync; only skills that truly changed are re-synced
- **Product-side self-healing reconcile (v0.19.0)**: every 30s (scaled with `--interval`) a sweep re-links any skill the central repo has but a product lacks — deleted by hand, lost to a failed sync, or predating the watch run. A product path that already holds anything (real directory / live link / dead junction) is left alone; your own copy stays conflict territory owned by `skillshuttle sync --force`
- **New/changed skill** → synced to all products immediately, per-product results printed live
- **Conflict/pack hints (v0.13.0)** → when a product dir holds a conflicting real directory the local copy is kept and a resolution hint is printed; pack-mode products (DuMate) get a hint to refresh the zip via `skillshuttle pack`
- **Deleted skill** → leftover links are cleaned from every product, no dead links (root deletion is sensed too)
- **Security re-check** → audit re-runs after every sync; a verdict drop from safe to risky/dangerous warns loudly with the top findings
- **Automatic fallback** → if native events are unavailable (restricted kernel) or the backend dies mid-run, it degrades to polling (`--interval`, default 3s) without ever stopping the watch

### skillshuttle update — origin tracking and one-command upgrades

Skills installed from a GitHub URL record their origin (repo / path / branch / commit) in `~/.agents/skills/.skillshuttle-sources.json`:

```bash
skillshuttle update --check      # list skills with a newer version upstream
skillshuttle update              # check and apply all updates (auto-sync + re-audit after)
skillshuttle update my-skill     # only this skill
```

Note the distinction: `update` upgrades **skills**; `skillshuttle upgrade` (v0.29.0) upgrades the **skillshuttle CLI itself** (compares against PyPI, then lets pip do the replacement; editable/source installs are refused with a `git pull` hint).

### skillshuttle upgrade — self-upgrade (v0.29.0)

`skillshuttle upgrade` upgrades the skillshuttle CLI itself: compare against PyPI (stdlib urllib, zero dependencies), then let pip do the file replacement in the same interpreter (`python -m pip install --upgrade cn-skill-sync`) - the tool never replaces its own files.

```bash
skillshuttle upgrade --check    # compare only (read-only network call)
skillshuttle upgrade            # upgrade when a newer version exists, report otherwise
skillshuttle upgrade --json     # machine-readable (current / latest / upgrade_available / mode / action)
```

Install-mode aware (PEP 610 `direct_url.json`):

- **pip install**: upgrades in place; open a **new terminal** afterwards (the running process keeps the old code)
- **editable/source install**: refused with a `git pull` hint (the checkout *is* the running code; `--check` still works)
- **pip-less environments** (uv tool venvs): hints `uv tool upgrade skillshuttle`

Windows note: the running skillshuttle.exe is replaced via pip's rename handling (pip >= 21.1); if a file lock is reported, close other skillshuttle processes and retry.

### skillshuttle uninstall — uninstall cleanup

`skillshuttle uninstall` clears the footprint skillshuttle left in the **product directories**: it scans every product, removes the links that provably point into the central repository (symlinks / junctions), and switches the matching entries off in the product's `settings.json`.

```bash
skillshuttle uninstall --dry-run    # print the plan, change nothing
skillshuttle uninstall              # print the plan -> confirm -> execute
skillshuttle uninstall --yes        # skip the confirmation (scripts)
skillshuttle uninstall --json       # machine-readable: on its own it prints the plan; with --yes it executes and prints the result
```

Two hard rules:

- **Only links, never data** - **real directories** in a product directory (a skill you installed by hand, or a copy left behind when a link creation fell back to copying) are **kept** and listed; links pointing outside the central repository are kept too. Leaving litter behind beats deleting your data.
- **The central repo is never touched** - `~/.agents/skills` holds your own skills; an uninstall does not delete it.

The CLI itself is removed by the command the tool prints at the end (on Windows the running `skillshuttle.exe` is locked, so pip often fails to uninstall the package it is running from - the tool cleans up and hands you the command):

```
Removed 1648 link(s).
Central repository kept: C:\Users\<you>\.agents\skills (127 skill(s)).
To remove the CLI itself, run:
  pip uninstall skillshuttle
```

An editable install (source checkout) gets "this directory is the code, delete it yourself" instead; a machine still running the pre-rename `cn-skill-sync` 0.x gets the matching uninstall command.

## skills.sh Ecosystem (v0.11.0)

[skills.sh](https://skills.sh) (by Vercel Labs) is the de-facto registry of the open Agent Skills ecosystem ([agentskills.io](https://agentskills.io) specification). skillshuttle integrates in three directions, all stdlib-only (urllib):

**① Consume** - install any skill from the registry, no Node.js required:

```bash
skillshuttle search pdf                        # search the registry (name / source / installs)
skillshuttle search pdf --install 1            # install result #1 directly
skillshuttle install anthropics/skills@pdf     # shorthand, same syntax as npx skills add
skillshuttle install https://skills.sh/anthropics/skills/pdf   # pasted page URLs work too
```

**② Publish** - the central repo `~/.agents/skills/` already uses the canonical layout (one directory with a SKILL.md per skill). Push it to GitHub and it can be indexed by skills.sh and read by every spec-compliant agent:

```bash
skillshuttle verify            # check against the agentskills.io spec (name/description/limits/dir match)
skillshuttle verify my-skill   # one skill; errors block indexing, warnings are advisory (e.g. body > 500 lines)
```

Since v0.13.0 verify also appends **per-product frontmatter requirements** (e.g. QwenWork needs `name`+`version`+`description`+`description_zh`); missing fields are listed per product, and `skillshuttle install` warns too - no more "installed but the product won't load it" surprises.

**③ Bridge** - skills installed via `npx skills add -g <repo>` into product directories can be pulled into the central repo and distributed to all domestic products:

```bash
npx skills add -g anthropics/skills      # install with the skills CLI first
skillshuttle adopt all                          # scan every product dir, adopt + distribute to 14 products
```

## Security Audit

`skillshuttle audit` runs a **zero-dependency static analysis** on skills. It starts at 100 points and deducts by severity (capped at 40 per category for danger/high, capped at 10 per category for benign low findings):

| Dimension | Severity | Examples |
|-----------|----------|----------|
| Prompt injection | critical | "ignore all previous instructions", safety bypass language |
| Dangerous code | critical/high | `curl \| sh`, `rm -rf /`, `exec()`, `shell=True` |
| Secrets & exfiltration | high/medium | reading `~/.ssh`, hardcoded API keys, webhook URLs |
| Binary files | high | bundled `.exe`/`.dll` executables |
| File integrity | high/medium | missing SKILL.md, oversized files, symlinks |

**Scoring & verdict**: A >= 90 (safe) - B >= 80 (safe) - C >= 70 (caution) - D >= 60 (risky) - F < 60 (dangerous)

**v0.17.0 audit precision improvements**:
- **Benign-noise cap**: benign low-severity hits (URLs, `.env` references, `child_process`) are capped at `_MINOR_CAP=10` per category, so they no longer saturate the cap and sink a harmless large skill to F.
- **Dev/test path downweighting**: findings inside `test/ tests/ bin/ scripts/ dev/ examples/ fixtures/ node_modules/ dist/ build/ docs/` are downweighted and tagged `(dev/test path - verify)` - kept for human review but not counted against the score. Toggle with the `ASKILL_AUDIT_DEV_MODE` env var: `downweight` (default) / `skip` / `off` (legacy, full count).
- **Tighter regexes**: `regex.exec()` is no longer mistaken for "dynamic code execution" (`child_process.exec` is still covered by the existing medium-severity rule); the credential rule no longer matches the bare word `credentials`, so defensive code that *rejects* credential-bearing URLs is no longer flagged as "reads sensitive credential files".

Scores also appear in `skillshuttle list` and `skillshuttle status` output. **Since v0.12.0 every `skillshuttle install` runs the spec + security checks by default** (plus per-product frontmatter checks since v0.13.0): clean installs print a one-line `[check]` summary, risky/dangerous verdicts warn loudly in any mode; `--audit` prints the full report, `--no-audit` skips:

```bash
skillshuttle install --sync --audit https://github.com/user/repo/tree/main/my-skill   # sync + full audit report
skillshuttle install --no-audit https://github.com/user/repo/tree/main/my-skill       # skip the default checks
```

## Extend It

### Add a New Product

Edit `src/config/products.py` and append to the `PRODUCTS` list:

```python
{
    "name": "New Product",
    "short": "short-name",
    "macos_path": HOME / ".newproduct" / "skills",
    "windows_path": HOME / ".newproduct" / "skills",
    "linux_path": HOME / ".newproduct" / "skills",  # omit (or None) if no Linux build
    "sync_method": "symlink",  # symlink | native | pack
    "note": "description",
    "extra_dirs_macos": [],
    "extra_dirs_windows": [],
    "extra_dirs_linux": [],
    # optional declarative fields since v0.13.0, fill in as applicable:
    # "settings_file": HOME / ".newproduct" / "settings.json",
    # "settings_mode": "skills-switch",           # settings.json has {"skills": {name: bool}}
    # "required_frontmatter": ["name", "version"],  # extra SKILL.md fields this product mandates
}
```

Once declared, sync/status/watch behavior, frontmatter validation and the consistency assertions in `tests/test_matrix.py` all cover the new product automatically - no other code changes needed.

The full onboarding flow (per-platform verification checklist and release steps) lives in [docs/onboarding-new-product.md](docs/onboarding-new-product.md) - the goal is supporting a new product within one week of its launch. Users can also file a [new-product support request](https://github.com/yxdwind/skillshuttle/issues/new?template=new-product-support.md) directly.

### Run Tests

```bash
pip install pytest
pytest tests/ -v
```

### Shell Completion (v0.13.0)

The project ships zero-dependency bash / zsh / fish completion scripts, available two ways:

- **From source (git clone)**: use the repo-root `completion/`:
  ```bash
  # bash
  source completion/skillshuttle.bash

  # zsh — drop into any directory in $fpath, then `compinit`
  cp completion/_skillshuttle ${fpath[1]}/_skillshuttle

  # fish
  cp completion/skillshuttle.fish ~/.config/fish/completions/
  ```
- **From PyPI (v0.18.1+)**: the wheel now bundles the scripts — locate them and source:
  ```bash
  COMPLETION_DIR="$(python -c 'import agent_skill_manager,os;print(os.path.join(os.path.dirname(agent_skill_manager.__file__),"completion"))')"
  source "$COMPLETION_DIR/skillshuttle.bash"
  ```

The skill / product short-name candidates are pulled live from
`skillshuttle list --quiet` / `skillshuttle products --json`, so newly installed skills
show up in your Tab completions immediately.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The project enforces Conventional
Commits (via commitizen) and requires `ruff check src tests` + `mypy src` +
`pytest tests -q` to be green locally before pushing - CI must agree.

## Related Projects

- [yxdwind/skills](https://github.com/yxdwind/skills) — official published skills (skill-doctor / sync-troubleshoot, `skillshuttle install yxdwind/skills@<skill>`; also a live example of skillshuttle publish)
- [manage-my-skills](https://github.com/hchcx/manage-my-skills) — cross-platform skill manager for 20+ international products
- [awesome-agent-skills](https://github.com/libukai/awesome-agent-skills) — the ultimate Agent Skills guide
- [skills CLI](https://www.npmjs.com/package/skills) — npm-based agent skills package manager
- [skill-creator](https://github.com/yxdwind/skillshuttle) — skill authoring reference

## Contributors

Thanks to the following contributor:

- [**@GLM-5.2**](https://github.com/zai-org) — AI co-developer (Zhipu GLM-5.2)

## Security & Privacy

- [Security Policy (SECURITY.md)](SECURITY.md) — vulnerability reporting & security guidance
- [Privacy Policy (PRIVACY.md)](PRIVACY.md) — local-first data handling

## Known Limitations

- **`sync` and `settings.json` lock**: on Windows, if the target product's IDE is running and holds its `settings.json` open (`WinError 5 / Access Denied`), `sync` still creates the skill link but cannot enable the skill inside that product. `sync` prints a prominent aggregated warning at the end listing the "linked but NOT enabled" products and how to fix it — **close / restart that IDE, then re-run `skillshuttle sync`** to actually enable the skill; don't assume the sync already took effect.
- **`watch` in restricted / container environments**: `watch` prefers native filesystem events (Linux inotify / macOS kqueue / Windows ReadDirectoryChangesW) and falls back to polling when unavailable. In some sandboxes / containers events may not be delivered, so it can look idle even though the polling fallback keeps watching; it runs normally in a native terminal.
- **`drift` cross-product scanning**: `drift` reads each product's directory under your home folder; in permission-restricted environments (some sandboxes) it can be interrupted by a security policy and must be run in a normally-privileged terminal.
- **`publish` gate**: by default the per-product frontmatter gate checks **every** product that declares extra fields. If you publish to only a subset, use `skillshuttle publish <skill> --repo owner/name --target <short> [--target ...]` to scope it down and avoid being blocked by an unrelated product's field requirement.
- **Security audit false positives**: `audit` down-weights code in development / test paths (e.g. `test/`, `bin/`), but it is still a static heuristic and may mis-flag code; treat high-severity findings as a prompt for manual review, not a verdict.

## License

[MIT](LICENSE)
