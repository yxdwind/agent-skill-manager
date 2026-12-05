---
name: askill-ops
description: |
  Drive the skillshuttle CLI (skillshuttle alias) to manage skills across 14
  Chinese AI agent products: diagnose machine health, check status, sync
  (all or targeted products) the central repo, install skills from GitHub,
  local dirs, skills.sh, archives or a team manifest, roll back bad
  updates, run security and attention-budget audits, pack zips for
  upload-only products, and clean dead links. Use when the user asks to
  sync, install, check, audit, fix, or troubleshoot their skills, or
  mentions askill, skill sync across products, or a skill missing in some
  agent.
version: 1.5.1
description_zh: |
  驱动 skillshuttle CLI（别名 skillshuttle）跨 14 个国产 AI Agent 产品管理技能：
  诊断机器健康、查看状态、定向或全量同步中央仓库、从 GitHub/本地目录/
  skills.sh/归档/团队 manifest 安装技能、回滚失败更新、跑安全与注意力
  预算审计、为仅支持上传的产品打包、清理死链。当用户要求同步、安装、检查、
  审计、修复、排障技能，或提到 askill、技能跨产品同步、某个产品里技能
  缺失时使用。
---

# skillshuttle Ops

Drive the `skillshuttle` CLI (from [skillshuttle](https://github.com/yxdwind/skillshuttle),
`pip install skillshuttle`; v1.0.0 unified the names - formerly the repo
agent-skill-manager / the PyPI package cn-skill-sync) or its permanent
`skillshuttle` alias to manage skills across 14 Chinese AI agent
products. The model: `~/.agents/skills/` is the single source of truth;
every product directory is a link to it.

## Mental model

- **Central repo**: `~/.agents/skills/` - the only real copy lives here.
- **Products**: AutoClaw2 / Kimi Code CLI / MiniMax Code / WorkBuddy / Trae /
  Trae CN / DuMate / CodeBuddy / Comate / Qoder CN / QwenWork (千问办公) /
  Qwen Code / DoubaoWork / ZCode. Each has its own directory (or shares one,
  or scans central natively, or imports zips - see `skillshuttle products`).
  TRAE SOLO and Qoder CN IDE were removed 2026-12 (merged/alias of Trae CN
  and Qoder CN); Qwen Code was added 2026-12.
- **Sync**: links, not copies. Editing central updates every product.

## Core commands

```bash
skillshuttle doctor [--json]       # machine health: git/proxy/central/broken links/settings locks
skillshuttle doctor --fix          # print a repair plan (dry-run); --apply executes only sync / sync --gc
skillshuttle status [skill]        # which products have which skill (json: --json)
skillshuttle sync [skill] [--force]  # distribute central -> all products
skillshuttle sync [skill] --only autoclaw2 kimi  # targeted: only these products
skillshuttle sync --gc             # remove product-side dead links (targets gone)
skillshuttle list                  # what is in the central repo
skillshuttle products [--json --paths]  # where each product's skills dir is (--paths: full portable declaration)
skillshuttle install <source>      # local path / GitHub URL / owner/repo@skill / .zip
skillshuttle install --manifest <path>  # align central to a team manifest
skillshuttle bundle [--external-only]  # export the manifest for teammates (--external-only: keep locally authored skills out of remote reinstalls)
skillshuttle verify [skill] [--format github]  # agentskills.io spec + per-product frontmatter (github: CI annotations)
skillshuttle audit [skill]         # security scan (injection / dangerous code / secrets)
skillshuttle audit --overlap       # deterministic duplicate-description ranking (lexical, no LLM)
skillshuttle audit --residency     # attention-budget: context cost of every description
skillshuttle audit --format github --fail-on D,F  # CI annotations with grade-gated exit code
skillshuttle drift [product]       # product-side skills that forked from central
skillshuttle adopt [platform_short] [skill]  # import a product-side real directory into central (backs up)
skillshuttle adopt --undo <skill>  # undo one auto-adopted skill (prints the plan and confirms)
skillshuttle update [--check]      # pull updates for git-tracked skills (auto-snapshot)
skillshuttle rollback <skill>      # restore the pre-update snapshot (one-step undo)
skillshuttle upgrade [--check]     # upgrade the skillshuttle CLI itself from PyPI (editable -> git pull hint; pip does the replacement)
skillshuttle get <source>          # preview SKILL.md without installing (also local dirs)
skillshuttle pack <skill>          # zip for upload-only products (DuMate)
skillshuttle remove <skill>        # DESTRUCTIVE - see safety rules
skillshuttle watch                 # blocking loop; auto-sync on every save
skillshuttle watch --auto-adopt    # watch + import new product-side skills into central (2s budget, ledger, never overwrites)
```

## Recipes

**User says "my skills are out of sync"**: run `skillshuttle status`, report the
summary, then `skillshuttle sync`. If output shows `SKIP conflict`, do NOT pass
`--force` - a real directory with different content exists in that product;
report it and suggest `skillshuttle adopt` to bring the changes into central first
(a botched adoption can be undone with `skillshuttle adopt --undo <skill>`).

**User says "install <name>"**: `skillshuttle install owner/repo@skill` (or the
GitHub URL). The install runs a spec + security check automatically; if it
prints a SECURITY WARNING, show the findings and let the user decide before
`skillshuttle sync`. If it prints `[product]` frontmatter issues, add the missing
fields to the central SKILL.md first, then sync.

**User asks "why is a skill not loading in product X"**: start with
`skillshuttle doctor --json` (proxy unreachable, broken links, settings locks -
the machine-level causes), then `skillshuttle status <skill>` (missing?), then
`skillshuttle verify <skill>` (missing frontmatter, e.g. QwenWork needs
`description_zh`?), then whether the product needs a restart. For zip-only
products (DuMate) run `skillshuttle pack <skill>` and tell the user to import it
in the app. Doctor reports dead links - clean them with `skillshuttle sync --gc`.

**User says "an update broke this skill"**: `skillshuttle rollback <skill>`
restores the snapshot that update took automatically; `skillshuttle rollback
--list` shows what is restorable. No snapshot means the skill was never
updated - say so instead of guessing.

**User wants a skill in only some products**: `skillshuttle sync <skill>
--only <short> [<short>...]` (shorts from `skillshuttle products`). Unknown
shorts abort with the valid list - relay it, do not guess.

**New machine / teammate setup**: `skillshuttle install --manifest
askill-manifest.json` after getting the manifest from the team repo (or
`skillshuttle bundle` to produce one from this machine).

**Before sharing a skill**: `skillshuttle verify <skill>` then
`skillshuttle audit <skill>` - grade below A means report the findings first.

## Safety rules

- `remove` and `sync --force` are destructive. Never run them without the
  user's explicit confirmation in the current conversation.
- `publish` pushes to a public GitHub repository - confirm the repo and the
  skill list with the user first.
- `watch` blocks the terminal - run it only when the user asks for a
  long-running watcher, not as a drive-by.
- If `sync` reports settings.json failures (locked by a running IDE), report
  that the skill is linked but not enabled, and suggest restarting the IDE
  and re-running sync. Do not retry in a loop.

## Output conventions

- Prefer `--json` when the result will be post-processed; human tables are
  for direct display.
- Exit codes: 0 success, 1 operational failure, 2 usage error - check them
  instead of parsing prose when scripting.
- Every command supports `-q/--quiet`; audit and status support `--json`.
