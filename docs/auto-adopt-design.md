# 设计摘要：产品侧 Skill 自动纳管（auto-adopt）

> **状态：已实现（2026-11-28，待下一次发版）。** 本文是 2026-11-28 十五轮追问（Q1–Q15）收敛出的共享理解，
> 用户确认后才动代码。基于最新代码 `8b10216` / v0.26.2。

## 1. 目标与一句话定义

**目标**：用户通过任何途径（产品 UI、`npx skills add`、手工复制）在某产品目录里安装了 skill，
skillshuttle 能把它自动收进中央仓库 `~/.agents/skills/`，从此进入统一的同步 / 审计 / 回滚链路。

**一句话定义**：开启 `--auto-adopt` 后，watch 发现**产品侧新出现的、中央没有同名的真实技能目录**时，
复制一份进中央并记账；不碰链接、不碰冲突、不碰用户已有目录。

## 2. 已定决策（Q1–Q14）

| # | 决策 | 结论 |
|---|------|------|
| Q1 | 触发信号 | 只认「含 `SKILL.md` 的**真实目录**」；symlink/junction 不算，`settings.json` 开关不算 |
| Q2 | 纳管动作 | `shutil.copytree` 复制到中央，与 `adopt` 一致；**不做**反向 junction |
| Q3 | 冲突边界 | 仅「中央无同名 + 产品侧真实目录」自动纳管；同名、链接、drift `differs`、settings 锁 → 人工 |
| Q4 | 产品范围 | 仅 symlink 产品；跳过 `native`（MiniMax Code）/ `pack`（DuMate） |
| Q5 | 挂载点 | 并入 `skillshuttle watch --auto-adopt`，**默认关闭**（opt-in） |
| Q6 | 来源产品 | 保留其真实目录、不替换为链接；由现有冲突保护自然跳过，输出提示 |
| Q7 | 来源证据 | 写 `~/.agents/skills/.askill-adoptions.json`；**不写** `.askill-sources.json` |
| Q8 | 多份同名副本 | 只纳管第一个，其余保留为 `drift` 并提示一次；不自动合并 |
| Q9 | 设计纪律 | 正式修订 `v0.15.0-plan.md` non-goal 与 `reliability-model.md` 单向链路 |
| Q10 | 存量扫描 | 开启时先全量扫一次存量，之后事件驱动 + 30s 兜底 |
| Q11 | 目录范围 | `primary + extra_dirs`，沿用 `get_all_product_dirs()` 枚举 |
| Q12 | 撤销 | `skillshuttle adopt --undo <skill>`：确认清单 → 删中央副本与分发链接 → **保留来源真实目录**；`--json` 为 dry-run |
| Q13 | 与修复路径交互 | 不改 `sync --gc` / `doctor --fix` 判定，只在提示文案补「可用 adopt --undo 撤销」 |
| Q14 | 验收 | 单测矩阵 + 真机冒烟 + 全量门禁 + wheel 冒烟（见 §6） |
| Q15 | 限流方式 | 不按个数限量；一次循环持续纳管，累计耗时 **2 秒**（`time.monotonic()`）即停，剩余候选下一轮继续，30 秒兜底保证最终一致 |

## 3. 机制与数据流

### 3.1 发现层（新增 `src/services/auto_adopt.py`）

```
scan_candidates(products=None) -> list[dict]
```

- 遍历 symlink 产品的 `get_all_product_dirs(sp)`（primary + extra_dirs）
- 每个条目必须同时满足：`is_dir()`、`(entry/"SKILL.md").exists()`、
  **不是** `is_symlink_or_junction(entry)`（Q1）、中央 `CENTRAL_DIR/<name>` 不存在（Q3）
- 同名多来源：按产品短名排序，只保留第一个，其余进入 `skipped` 列表供 drift 提示（Q8）
- 返回 `{name, product_short, source_path, content_hash}`

### 3.2 纳管层

```
adopt_one(candidate) -> dict
```

- `shutil.copytree(source_path, CENTRAL_DIR/name)`，与 `adopt.py:138` 语义一致
- 写 `.askill-adoptions.json`：`{version: 1, entries: {name: {product_short, adopted_at, content_hash, source_path}}}`
- **不调用 `sync_skill`**：复制会改变中央目录的 mtime，现有 watch 的 central 事件（watch.py:319-340）
  会自动触发同步；来源产品的真实目录被冲突保护跳过，其余产品拿到链接——正是 Q6 的结果。
  这样避免重复实现分发，也保持单一事件源。

### 3.3 与 watch 循环的集成（`src/services/watch.py`）

| 位置 | 改动 |
|---|---|
| `watch_loop` 入口 | `auto_adopt=False` 参数；开启时先执行一次 `scan_candidates()` + `adopt_one()`（Q10 存量） |
| watcher 构造 | 除 `create_watcher(CENTRAL_DIR)` 外，为每个 symlink 产品目录建 backend（Q5 文件事件）；任一 native backend 失败按现有 `backend-fallback` 模式逐个降级 poll |
| 主循环（watch.py:299-375） | 产品侧事件 → 对对应产品执行 `scan_candidates()`；central 事件仍走原有 `changed/deleted` 分支 |
| 30 秒对账（watch.py:378-385） | 复用 `reconcile_every`，顺带做一次全量 `scan_candidates()`（Q10 兜底） |
| JSON 事件流 | 新增 `auto-adopt` / `auto-adopt-skipped` 事件；字段含 skill、product、reason |

**循环安全**：central → 产品的同步产物是**链接**，按 Q1 不触发发现，因此不会自激。

### 3.4 撤销（`adopt --undo`）

1. 读 `.askill-adoptions.json`，找不到则报错退出 1
2. 打印将删除的中央目录与将清理的产品链接清单；默认要求确认
3. `--json` 只输出计划不执行（dry-run，Q12）
4. 执行：`remove_skill(name)` 清中央副本与各产品链接 → 删除审计条目 → **来源产品真实目录原样保留**

### 3.5 提示文案（Q13）

- `drift` / `doctor --fix` 的 `drift-candidates` 文案补一句：若该目录来自 auto-adopt，用 `skillshuttle adopt --undo <skill>` 撤销
- 判定逻辑本身不变：`drift.find_drift()` 仍把中央缺失的真实目录标为 `new`，`doctor --fix` 仍只提示

## 4. 不变量（铁律，不得因本功能松动）

1. **中央仍是唯一权威源**：复制方向 product → central 只发生在「中央没有同名」时；任何已有内容都不被覆盖。
2. **真实目录永不被自动覆盖或删除**：来源产品的真实目录保留；`sync --force` / `drift` / `adopt` 仍由人决定。
3. **opt-in**：不开 `--auto-adopt` 时，`watch` 行为与今天逐字节一致。
4. **不发版即不改数据**：审计日志是唯一新增的持久状态，不写 `.askill-sources.json`，不影响 `update` / `rollback` / `manifest`。

## 5. 影响文件

| 文件 | 改动 |
|------|------|
| `src/services/auto_adopt.py` | **新增**：扫描、纳管、审计读写、undo 计划 |
| `src/services/watch.py` | 集成 auto_adopt 参数、产品目录多路 watcher、存量扫描、30s 兜底、事件输出 |
| `src/controllers/parsers/operations.py` | `watch --auto-adopt` flag |
| `src/controllers/parsers/distribution.py` | `adopt --undo <skill>` 与 `--json` |
| `src/controllers/cli.py` | `_dispatch_watch` 透传；`_print_adopt` 分派 undo |
| `src/services/drift.py` 或 `cli.py` 提示段 | 补 undo 提示文案（Q13） |
| `tests/test_auto_adopt.py` | **新增**：§6 单测矩阵 |
| `docs/reliability-model.md` / `docs/v0.15.0-plan.md` | 修订单向链路与 non-goal（Q9） |
| `README.md` / `README.en.md` / `CHANGELOG.md` | 用法与记录 |

## 6. 验收（Q14）

1. **单测矩阵**：新建真实目录触发 / 链接不触发 / 同名冲突不动 / native+pack 跳过 /
   extra_dirs 覆盖 / 多副本只纳管第一个 / 审计日志写入 / undo 恢复且保留来源目录 /
   默认关闭时 zero side effect / 启动全量扫描 / 30s 兜底 / JSON 事件格式。
2. **真机冒烟**：临时目录造一个产品目录 → 开启 `--auto-adopt` → 确认中央出现副本、审计记录生成、
   来源目录仍在 → `adopt --undo --json` 输出计划 → 确认执行后恢复原状。
3. **门禁**：全量 pytest、ruff、mypy、wheel 冒烟全绿；CI 8/8。

## 7. 已知风险与缓解

| 风险 | 缓解 |
|------|------|
| 多路 watcher 数量膨胀（13 产品 × 多目录） | 共享同一 backend 类型、统一 wait；native 失败逐个降级 poll，不整环崩溃 |
| 事件风暴 / 批量纳管 | **时间预算 2 秒**：一次循环内持续纳管，`time.monotonic()` 累计超 2 秒即停，剩余候选下一轮继续；不需要额外队列状态（中央仍无同名，下一轮自然重新发现），30s 兜底保证最终一致 |
| 产品目录不可读 | 跳过该产品并输出事件，不让 watch 退出 |
| 用户把临时目录放进产品目录 | `SKILL.md` 门槛 + 审计日志可追溯 + undo 一键撤销 |
| 文档与行为再次不一致 | 本摘要的 Q9 修订与功能同批提交；`docs/reliability-model.md` 明确「单向为主 + 一个窄入口」 |

---

*实现记录：`src/services/auto_adopt.py` + watch/CLI 集成，12 项单测通过。与本文唯一的实现层差异：产品目录 watcher 负责捕获与去抖，主循环 2 秒扫描保证最终一致（行为等价，代码更简单）。*
