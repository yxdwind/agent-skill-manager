# Changelog

All notable changes to **skillshuttle** are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

> The package is published on PyPI as **`skillshuttle`** (v1.0.0+; `cn-skill-sync`
> frozen at 0.31.0). The import
> name `agent_skill_manager` is kept for the python package to avoid
> confusion with skill-creator projects). ``pip install skillshuttle``.

## Unreleased

## v1.1.0 (2026-12-05)

### Feat

- **uninstall**: new `skillshuttle uninstall` command - clears the footprint skillshuttle left in the product directories. It scans every product and removes the links that provably point into the central repository (symlinks / junctions, dead ones included), switches the matching entries off in a product's `settings.json`, and reports everything it kept: real directories (skills you installed by hand, or copies left behind when a link creation fell back to copying) and links pointing elsewhere are never deleted. The central repository `~/.agents/skills` and your own skills are never touched. `--dry-run` prints the plan, `--yes` skips the confirmation, `--json` prints the plan (or the result, with `--yes`) as JSON. The CLI distribution itself is not uninstalled by the tool - Windows locks the running `skillshuttle.exe`, so pip usually cannot remove the package it is running from; the command prints the right `pip uninstall` / `uv tool uninstall` line instead

### Docs

- **docs**: the usage block and the three shell-completion scripts now list **every** command - `doctor`, `rollback`, `bundle`, `get`, `upgrade` and `drift` were missing from the completions and five of them from the usage text, so a new user typing `skillshuttle` saw a third of the tool. A new test (`tests/test_completion.py`) compares the registered subcommands against every user-facing list (and checks that the packaged copies of the completions match the repo ones), so the next added command fails the build instead of being invisible

## v1.0.2 (2026-12-05)

### Fix

- **scripts**: the product count was published by hand, so it drifted - the README badge said 15 while `skillshuttle products` printed 14. `release.py` now rewrites the products badge, `SKILL.md`, `package.json`, `pyproject.toml` and the promo drafts from `len(PRODUCTS)` like every other public number, so the `release.py --check` gate (a CI job) fails on the next drift instead of letting it ship

### Docs

- **docs**: the product count now reads 14 everywhere it is published - the README badges (both languages), `SKILL.md`'s frontmatter, `package.json`'s description, `CONTRIBUTING.md` and the four `docs/promotion/` drafts; `SKILL.md`'s product table now mirrors the 14 rows of `src/config/products.py` (TRAE SOLO CN and Qoder CN IDE are aliases of Trae CN / Qoder CN, and Qwen Code was missing)
- **docs**: a customer upgrade guide for machines still on the frozen `cn-skill-sync` 0.x distribution - per-scenario steps (pip / pipx / uv / from source), a verification checklist, an asset-safety statement, a rollback path and an FAQ (`docs/upgrade-to-1.0.md`)
- **assets**: `docs/social-preview.png` and `docs/demo.gif` regenerated - they advertised "15 products" and the pre-rename `askill` command; their generators no longer hardcode the old project path and now write into this repository

## v1.0.1 (2026-12-05)

### Fix

- **cli**: sweep remaining askill command mentions to skillshuttle in help and output
- **cli**: usage line follows the entry point (skillshuttle primary, askill alias)
- **welcome**: 14 products (was 15) + test expectation follows the skillshuttle banner
- **cli**: version banner and welcome say skillshuttle, not agent-skill-manager

### Docs

- **changelog**: post-1.0.0 fixes into Unreleased; header blockquote says skillshuttle
- metrics row for the v1.0.0 skillshuttle rebrand release

## v1.0.0 (2026-12-05)

### Changed

- **rename**: the project is now `skillshuttle` everywhere - PyPI package `cn-skill-sync` -> `skillshuttle`, GitHub repo `agent-skill-manager` -> [`yxdwind/skillshuttle`](https://github.com/yxdwind/skillshuttle) (old URLs 301-redirect), and the CLI gains a primary `skillshuttle` command with `askill` kept as a permanent alias entry point (same function, so old docs, skills.sh listings and muscle memory keep working); the import package stays `agent_skill_manager` (deliberate, avoids churn with no user benefit)
- **upgrade**: `skillshuttle upgrade` detects machines still running the legacy `cn-skill-sync` distribution and prints a two-step migration (`pip uninstall cn-skill-sync` then `pip install skillshuttle`) instead of upgrading in place - both distributions would otherwise register the same console scripts; editable installs still get the `git pull` answer, and `--check` mentions the rename
- **completion**: the shipped shell-completion scripts (bash/zsh/fish) still complete the `askill` alias form; `skillshuttle` completion lands in a follow-up

### Deprecated

- the `cn-skill-sync` PyPI package is frozen at 0.31.0 and receives no further releases; install `skillshuttle` instead (PyPI metadata cannot be edited post-upload, so the old project page keeps its old description)

## v0.31.0 (2026-12-03)

### Added

- **config**: Qwen Code (Alibaba's open-source CLI, `~/.qwen/skills/`, all three platforms) - already listed upstream by npx skills; also scans `~/.agents/skills/` natively like AutoClaw2/ZCode; do not confuse with QwenWork (千问办公), a different Alibaba product

## v0.30.0 (2026-12-03)

### Ci

- **ci**: split the macOS test matrix into a separate non-gating workflow (`ci-macos.yml`) - the macOS runner pool kept cancelling queued jobs without ever starting them (steps=0 after ~15 min), turning ci.yml red with no test failure and blocking releases through `release.py`'s `wait_for_ci`; macOS tests still run on every push, a kqueue regression stays visible on its own badge, it just cannot block a release

### Removed

- **config**: TRAE SOLO CN - SOLO Agent merged into the unified Agent per Trae's official changelog (docs.trae.cn, 2026-10); the `~/.trae-cn/skills/` directory stays covered by the Trae CN entry
- **config**: Qoder CN IDE - a pure alias of Qoder CN (both share `~/.qoder-cn/skills/`); the IDE form remains an official product line but the registry keeps a single row

### Changed

- **config**: display names updated to the current brands - Kimi → Kimi Code CLI (Moonshot's open-source CLI), QwenWork → 千问办公 (Alibaba unified the "千问" brand in 2026-02); Comate's note records the 2026-09 organizational merge into Baidu's DuMate matrix; short names and paths unchanged

## v0.29.0 (2026-12-02)

### Feat

- **cli,services**: `askill upgrade` upgrades the CLI itself from PyPI - compares the running version against the PyPI JSON API (stdlib urllib, zero dependencies), detects the install mode via PEP 610 `direct_url.json` (editable installs are refused with a `git pull` hint; pip-less uv venvs get the `uv tool upgrade` hint) and delegates the replacement to `sys.executable -m pip install --upgrade cn-skill-sync`; `--check` compares only, `--json` is machine-readable

## v0.28.0 (2026-11-29)

### Feat

- **scripts,ci**: one-command release pipeline (`python scripts/release.py 0.28.0`) - bumps the version in all five sources, rewrites the public numbers from measured facts, generates the changelog section from the commits, runs the gates, waits for CI to go green before tagging, publishes to PyPI, verifies the install from the real index and creates the GitHub Release; `--dry-run` shows the plan, `--check` audits the numbers and is wired into CI as a build gate

### Docs

- **consistency**: the README test badge now carries the collected count instead of the passed count, which differed per platform because one test is Windows-only

## v0.27.0 (2026-11-29)

### Feat

- **cli,services**: opt-in `askill watch --auto-adopt` imports new product-side skill directories into the central repo (2-second time budget, `.askill-adoptions.json` ledger, `askill adopt --undo <skill>`); existing content and real directories are never overwritten or deleted

### Fix

- **watch**: `--auto-adopt` now creates the central repository when it is missing - the feature exists to populate it, and the old guard made it unreachable on a fresh machine; without the flag the behaviour (and the onboarding hint) is unchanged
- **watch**: every JSON event is written with `flush=True`, so `askill watch --json | consumer` sees events immediately instead of after the pipe buffer fills

### Docs

- **consistency**: release number discipline - test badge and project tree now read 420 tests / 33 files, `docs/promotion/` drafts follow, and the command-count reproduce command points at `src/controllers/parsers/` (the old `grep -c add_parser src/controllers/cli.py` returns 0 since the parser split)

## v0.26.2 (2026-11-28)

### Fix

- **watch**: rewrite the Windows backend as OVERLAPPED ReadDirectoryChangesW - events were lost in the startup window and inside the debounce absorb (stress loop: 11/60 lost -> 0/60)

## v0.26.1 (2026-11-28)

### Fix

- **status**: grouped vertical layout when the product table can not fit

## v0.26.0 (2026-11-16)

### Feat

- **cli,services**: `askill products --json --paths` exports the full cross-platform declaration with portable `~/` paths and derived `shared_with`; `scripts/export_agents_md.py` renders an upstream-ready agents.md fragment plus an optional coverage-gap report
- **scripts,ci**: read-only upstream path drift check (`scripts/check_upstream_paths.py`) with a weekly scheduled report; network failures are reported as `unknown` and never fail the job or masquerade as "no drift"
- **cli,services**: `askill doctor --fix` prints a read-only repair plan (dry-run) and `--apply` executes only `sync` / `sync --gc`; `docs/reliability-model.md` documents the five-stage consistency chain
- **cli,services**: `verify --format github` / `audit --format github --fail-on D,F` emit CI annotations with grade-gated exit codes; `audit --overlap` ranks description duplicates deterministically (word tokens + CJK bigrams, no LLM); `bundle --external-only` and manifest `origin` tags keep locally authored skills out of remote reinstalls; example workflow at `docs/examples/skill-gate.yml`
- **tests,docs**: packaging whitelist ↔ on-disk subpackage consistency lock (prevents the v0.20.0 missing-subpackage wheel), real Windows `mklink /J` junction regression, and `docs/metrics.md` monthly observable baseline with no built-in telemetry
- **refactor**: split the argparse command tree into `controllers/parsers/` (distribution / authoring / operations); `_build_parser()` stays as the stable entry point, registration order and every flag unchanged; wheel smoke test verifies 21 commands in a clean venv

### Docs

- **consistency**: align Python floor / test count / command count with v0.25.0 (`3.10+`, 362 passed, 21 commands); sync `package.json` version; add release number-discipline checklist to `CONTRIBUTING.md`
- **competitive-research**: 2026-11-15 revision note — `npx skills` and `dsh-skills-manager` now cover several domestic product paths, so the "no one covers the domestic matrix" claim no longer holds
- **naming**: document the repo / PyPI package / CLI command split and the unrelated PyPI `askill` package
- **market-analysis**: record the 2026-11-16 upstream PR closure as an observed Bear signal - maintainers recommend a shared `.agents/skills` path and decline product-specific path entries; update the monthly metrics baseline accordingly

## v0.20.1 (2026-11-03)

### Fix

- **packaging**: ship the sync subpackage in the wheel

## v0.25.0 (2026-11-13)

### Feat

- **cli,services**: sync --gc dead-link cleanup; doctor names dead links; get supports local dirs

## v0.24.0 (2026-11-13)

### Feat

- **cli,services**: per-product --only targeting + update snapshots with rollback

## v0.23.0 (2026-11-13)

### Feat

- **cli,services**: askill doctor - environment & repository health diagnostics

## v0.22.0 (2026-11-12)

### Feat

- **cli,services**: reference tier get, archive install, proxy-aware clone errors

### Chore

- **gh**: dependabot, CodeQL, CoC, issue templates

## v0.21.0 (2026-11-03)

### Feat

- **cli,services**: team manifest sync + attention-budget audit
- **marketing**: askill-ops - agent-facing self-management skill

### Fix

- **packaging**: ship the sync subpackage in the wheel

### CI

- **release**: smoke-install the built wheel before publishing

## v0.20.0 (2026-11-03)

### Feat

- **status**: n/a rows carry reason; move list_skills to inventory

### Refactor

- **cli**: table-driven command dispatch
- **services**: split sync.py into a seam-preserving sync package

## v0.19.1 (2026-10-12)

### Documentation
- **New comparison section in both READMEs** (「与同类工具的区别」/ "How It
  Compares"): 15 domestic Chinese agent products vs. the international-agent
  focus of tools like the PyPI package `agent-skill-manager`, plus the
  central-repo single-copy sync model, self-healing `watch`, offline-first
  operation, install-time security audit, and one cross-platform link semantic.
- **Corrected the `askill watch` docs.** The README still described the 30s
  sweep as a snapshot-rescan safety net — the pre-v0.19.0 behavior. Since
  v0.19.0 that sweep is `reconcile_missing()`, which re-links any skill the
  central repo has but a product lacks. The docs had not caught up when
  v0.19.0 shipped.
- Both READMEs now state why the package name stays `cn-skill-sync` (the
  `agent-skill-manager` name on PyPI is taken by another project, and PyPI
  names cannot be transferred).

## v0.19.0 (2026-10-12)

### Added
- **`watch` now self-heals product-side link loss.** The snapshot diff only
  ever sees changes *inside* the central repository, so a link that went
  missing on the product side stayed missing forever: deleted by hand, lost to
  a sync that failed (an IDE holding `settings.json`), or never created
  because the skill predated the watch run. A new `reconcile_missing()` sweep
  runs every `max(cadence, RECONCILE_INTERVAL_S)` seconds and re-links any
  skill the central repo has but a product lacks.

  Scope is deliberately narrow — only "central has it, the product lacks it"
  is repaired. A product path that already holds anything (a real directory,
  a live link, a dead junction) is left alone, so a user's own copy stays
  conflict territory owned by `askill sync --force`. Product directories that
  do not exist are skipped: the product simply is not installed here. In JSON
  mode the sweep emits a `reconcile` event.

  This also makes the startup banner honest — it used to advertise
  "reconcile every 30s" while no reconciliation existed. The banner no longer
  claims a cadence it does not keep.

### Changed
- **Dropped `_is_junction()`** (`services/sync.py`), the last `fsutil
  reparsepoint query` caller. It spawned a subprocess per call and was blind
  to dangling junctions. `adopt_from_platform` now uses
  `filesystem.is_symlink_or_junction`, which is `lstat`-based (see v0.18.3)
  and equivalent-or-better on every platform. Tests that patched
  `_is_junction` now patch `is_symlink_or_junction`.

### Documentation
- README (both languages) warn that `pip install askill` installs an
  **unrelated** PyPI package — the install name is `cn-skill-sync`, only the
  command is `askill`.
- Refreshed the test count (296 -> 309) and the stale numbers in the three
  unpublished promotion drafts: 11 -> 15 products, 76 -> 309 tests,
  `pip install askill` -> `cn-skill-sync`, "PyPI coming soon" -> live. The
  OSCHINA draft's reparse-point section was rewritten — it still described
  the pre-v0.18.3 `fsutil` approach.

## v0.18.3 (2026-10-12)

### Fixed
- **Deleting a skill left dead junctions in every product.** `watch` detected
  the deletion but could not remove the links it had created, so each product
  kept a junction pointing at a target that no longer existed — surfacing as a
  broken skill entry in the IDE. Root cause: `is_symlink_or_junction()` gated
  on `path.exists()`, which *follows* the link and reports `False` once the
  target is gone (and `Path.is_symlink()` is `False` for a Windows junction
  either way), so a dangling junction looked like a plain missing path.
  The reparse-point attribute is now read from `os.lstat()`, which opens the
  path itself rather than its target — this also drops the per-call `fsutil`
  subprocess. `remove_path()` had the same early-return and is fixed with it;
  it now removes a link as a link (never through its target) and no longer
  falls over on a dangling POSIX symlink.

  Verified on a real Windows box: create a skill while `askill watch` runs →
  it syncs to 11 products; delete it from the central repo → the log now
  reports `cleaned leftovers from: autoclaw2, codebuddy, comate, ...` and zero
  junctions remain. Before the fix the same run left 10 dead junctions behind.

## v0.18.2 (2026-10-11)

### Fixed
- CI `Lint (ruff)` was red since v0.17.0: RUF001 flagged the fullwidth
  punctuation in the Chinese UI strings (`：` `（` `）` `，` …) as "ambiguous"
  characters. For CJK text those are the correct characters, not homoglyph
  look-alikes, so `lint.allowed-confusables` now allowlists CJK punctuation.
  RUF001 keeps its real value elsewhere (Cyrillic / Greek look-alikes in
  identifiers and URLs) instead of being disabled outright. The two now-
  redundant `# noqa: RUF001` comments were removed.
- CI `Type check (mypy)` was red since v0.17.0: `src/services/audit.py`
  appended a `dict[str, object]` to `list[Finding]`. `Finding` is now split
  into `_FindingCore` (required keys) and `Finding(_FindingCore,
  total=False)`, which adds the optional `dev_context` marker — so the
  dev/test-path tag is part of the declared schema rather than an untyped
  extra key, and `_scan_text`'s finding literal is checked against it.

## v0.18.1 (2026-10-11)

### Fixed
- `agent_skill_manager.completion` subpackage `__init__.py` shipped with an
  unclosed docstring (syntax error) in 0.18.0. It was never imported by the
  runtime code, so 0.18.0 worked at runtime and all tests passed, but the
  file was invalid and broke static checks. The subpackage is now valid
  (exposes `COMPLETION_DIR`) and `import agent_skill_manager.completion`
  works.
- `release.yml` no longer triggers on both `release: published` and
  `push: tags` — that double-trigger fired two publish runs per release and
  the second always failed with a "version already exists" 409 on PyPI. It
  now triggers on tag push only (with `workflow_dispatch` for manual re-runs).

## v0.18.0 (2026-10-11)

### Added
- `askill --version` global flag (the `version` subcommand still works).
- `askill publish --target <short>` (repeatable): scope the per-product
  frontmatter gate to the products you actually publish to, so an unrelated
  product's requirement can no longer block a single-platform publish.
- Shell-completion scripts (`askill.bash` / `_askill` / `askill.fish`) are
  now bundled inside the PyPI wheel via package-data; pip users can source
  them from the installed package location.
- README "Known Limitations" section (settings.json lock, watch in
  restricted environments, drift permissions, publish gate, audit FPs).

### Changed
- `askill update --check` human output now prints a header with a status
  legend (up-to-date / update-available / untracked / missing / error) so
  the `missing` status is self-explanatory.
- `askill watch` prints a clearer, flushed startup banner (watching path,
  mode, Ctrl+C hint) so users can confirm it is alive.
- Cross-referenced the PyPI package name (`cn-skill-sync`) and the GitHub
  repo name (`agent-skill-manager`) in the README top and the PyPI
  description to lower discovery friction.

## v0.17.0 (2026-10-11)

### Fixed

- **sync**: 当目标产品 IDE 正在运行并锁住 `settings.json`（Windows 常见，报 `WinError 5` / 拒绝访问）时，链接仍会创建，但 `sync` 末尾现在聚合打印醒目的提示，明确列出「已链接但未启用」的产品与 `settings.json` 路径，并指导用户关闭/重启 IDE 后重跑 `askill sync` 让 skill 真正生效（不再静默白做）。

### Changed

- **audit**: 提升安全评测精度，降低误报——
  - 良性 low 级命中（URL、`.env` 引用、`child_process`）每类单独封顶（`_MINOR_CAP=10`），不再刷满分类上限把无害的大 skill 误评成 F；
  - 开发/测试路径（`test/ tests/ bin/ scripts/ dev/ examples/ fixtures/ node_modules/ dist/ build/ docs/` 等）里的发现降权并标注 `(dev/test path - verify)`，保留供人工复核但不拉低评分；可用 `ASKILL_AUDIT_DEV_MODE`（`downweight` 默认 / `skip` / `off`）切换；
  - 收紧两处过宽正则：`regex.exec()` 不再误判为「动态代码执行」（`child_process.exec` 仍由中危规则覆盖）；移除凭据检测对裸词 `credentials` 的匹配，防御性「拒绝携带凭据的 URL」代码不再被误判为「读取敏感凭据文件」。
  - 实测评分对比（真实数据）：`archify` 57/F → 77/C、`book-to-skill` 42/F → 77/C；含真实 prompt injection 的 `agently-mail` 仍保持 57/F 不被洗白。

## v0.16.1 (2026-10-05)

### Fix

- **publish**: preserve leading slash on absolute Unix remote paths

## v0.16.0 (2026-10-05)

### Feat

- **cli,v016**: exit-code contract + askill drift scan

### Fix

- **watcher**: signal event on reader-thread failure (Windows root deletion)

## v0.15.0 (2026-10-04)

### Feat

- **cli**: R3 — list --json publish fields + watch --json event stream
- **publish**: askill publish — one-command skill publishing (v0.15.0 R2)
- **new**: askill new skill scaffolding (v0.15.0 R1)

## v0.14.2 (2026-10-03)

### Fix

- **sync**: audit P3-7/8 — per-worker exception fallback + shared-dir failure propagation

## v0.14.1 (2026-10-03)

### Fix

- **cli**: audit P1/P2 — dedupe sync call, install-None crash, quiet/json contract, exit codes

## v0.14.0 (2026-10-02)

### Feat

- **cli**: global --quiet / --json + golden-sample fixtures + CHANGELOG

### Fix

- **test**: write_text 显式声明 encoding 防止 Windows cp1252 截断中文
- **sync,sources**: three P0 hardening fixes (v0.13.x)

### Refactor

- **perf,quality**: concurrent sync/audit + ruff + mypy in CI
- **cli**: argparse subcommands + status adaptive table + drop dead field

## v0.13.0 (2026-10-01)

### Feat

- v0.13.0 跨产品一致性对齐——sync 冲突保护 + 按产品 frontmatter 校验 + 统一输出
- v0.12.0 A 档优化——install 默认安全检查 + 空仓库引导 + search --install + SKILL.md 触发面补全
- v0.11.0 接入 skills.sh 生态（search + owner/repo@skill 简写安装 + verify 规范检查 + adopt all）
- v0.10.0 Linux 支持 + askill watch 升级为原生文件事件驱动
- v0.9.0 新增 Trae CN/TRAE SOLO CN/Qoder CN/Qoder CN IDE/ZCode/AutoClaw2 支持
- v0.8.0 askill watch + update (origin tracking, auto sync/clean/audit)
- PyPI 包名切换 askill + 第二梯队推广资料
- audit/status 输出增加来源尾注（自传播）

### Fix

- 四个产品路径测试改为平台感知，Linux 上断言无 linux_path
- 测试夹具补 linux_path，修复 ubuntu CI 失败

## v0.7.0 (2026-09-07)

## v0.6.0 (2026-08-31)

### Feat

- 新增千问办公(QwenWork)与豆包工作(DoubaoWork)支持，产品数 9 -> 11
- list/status 命令增加安全评测评分显示
- 新增安全评测(audit)功能，支持 skill 静态安全分析
- install --sync 支持 GitHub URL 一键安装并同步到所有平台

### Fix

- get_status now checks extra_dirs; add detailed comments and tests
- sync extra_dirs (e.g. AutoClaw ~/.openclaw-autoclaw/skills)

### Refactor

- 完善类型注解（TypedDict/ProductSpec/Finding），修复 editable 安装映射
- reorganize src into layered subpackages (config/controllers/models/services/utils)
- flatten package into src/ and relocate egg-info

## v0.1.0 (2026-08-11)
