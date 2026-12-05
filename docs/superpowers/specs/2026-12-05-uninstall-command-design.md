# `skillshuttle uninstall` — 设计规格

> 日期：2026-12-05　状态：已批准，待实现　作者：Albert + MCode

## 1. 为什么需要

现有 22 条命令里没有「卸载」：

- `remove <name>` 删的是**一个 skill**（中央仓库 + 各产品链接）
- `upgrade` 升级的是 **CLI 自身**
- `adopt --undo` 撤销的是**一次自动纳管**

缺的是把 skillshuttle 本身从机器上撤干净：用户换机器、换工具链、或只是想确认「我装了些什么」时，
需要一条命令把**托管足迹**收掉，而不是让用户自己去 14 个产品目录里手删链接。

## 2. 范围（已确认）

| 做什么 | 不做什么 |
|---|---|
| 删除各产品目录里 **skillshuttle 托管的链接**（symlink / junction） | 不删中央仓库 `~/.agents/skills` 及其中的 skill |
| 关掉 WorkBuddy / CodeBuddy `settings.json` 里对应技能的开关 | 不删产品目录里的**真实目录**（手工安装或降级复制），只报告 |
| 打印卸载 CLI 自己的命令，由用户执行 | 不自动执行 `pip uninstall`，不起后台进程 |
| 报告一切被保留的东西 | 不提供 `--purge` 之类的彻底删除中央仓库的开关 |

**核心原则**：只删**能证明指向中央仓库**的链接。读不出目标（死链、权限不足）的条目一律保留并报告——
宁可留垃圾，不可误删。

## 3. 命令表面

```
skillshuttle uninstall              # 打印计划 → 询问确认 → 执行 → 打印结果
skillshuttle uninstall --dry-run    # 只打印计划，不动任何东西
skillshuttle uninstall --yes        # 跳过确认直接执行
skillshuttle uninstall --json       # 机器可读输出
```

标志语义（刻意与 `adopt --undo` 区分）：

| 标志 | 语义 |
|---|---|
| `--dry-run` | 绝不改任何东西 |
| `--yes` | 跳过交互确认 |
| `--json` | **只决定输出格式**，不决定是否执行 |

组合行为：

- `uninstall` → 人类可读计划 → 确认 → 执行 → 人类可读结果
- `uninstall --dry-run` → 人类可读计划，不改东西
- `uninstall --json` → 计划 JSON，不改东西（不弹提示，避免污染 JSON 流）
- `uninstall --json --yes` → 执行，结果 JSON

退出码：`0` 成功或计划已打印，`1` 运行出错，`2` 用法错误。

## 4. 分类规则

扫描 14 个产品（`PRODUCTS`）的主目录与 `extra_dirs_*` 备用目录，把每个条目归为三类：

| 类别 | 判定 | 动作 |
|---|---|---|
| 托管链接 | `is_symlink_or_junction(entry)` **且** 解析后的目标在 `CENTRAL_DIR` 内 | **删除** |
| 外部链接 | 是链接，但目标不在中央仓库内 | 保留 + 报告 |
| 真实目录 | 不是链接 | 保留 + 报告 |

「目标解析」优先用链接的原始目标（`os.readlink`，Windows 上 junction 亦可读），失败再退回
`Path.resolve()`；两条路都读不出目标的条目归入「保留 + 报告」。

连带处理：被删掉的链接若对应产品带 `settings_file` 且 `settings_mode == "skills-switch"`，
按 `remove` 的既有做法（`engine._disable_in_settings`）关掉对应条目。

## 5. 自我卸载

CLI 无法可靠地卸载自己：Windows 上正在运行的 `skillshuttle.exe` 被占用，`pip uninstall` 常常失败。
因此本命令**只负责清理托管足迹**，最后打印由用户执行的命令：

```
Removed 12 link(s) across 6 product(s).
Kept 3 real director(ies) (listed above).
Central repository kept: C:\Users\<user>\.agents\skills (8 skill(s)).
To remove the CLI itself, run:
  pip uninstall skillshuttle
```

发行版名与安装模式复用 `services/upgrade.py: detect_install_mode()`：

- `pip` → `pip uninstall skillshuttle`
- `no-pip`（uv tool venv）→ `uv tool uninstall skillshuttle`
- `editable`（源码检出）→ 提示「这个 checkout 就是代码本身，请自行删除目录」，不给 pip 命令
- 装的是改名前的 `cn-skill-sync` → `pip uninstall cn-skill-sync`

## 6. 代码结构

| 文件 | 改动 |
|---|---|
| `src/services/uninstall.py` | **新增**：`build_plan()` / `apply_plan()`，纯逻辑 |
| `src/utils/filesystem.py` | 复用 `is_symlink_or_junction()` / `remove_path()`；可能补一个读取链接原始目标的小工具 |
| `src/controllers/parsers/operations.py` | 新增 `add_uninstall()`（与 `upgrade` 同组） |
| `src/controllers/parsers/__init__.py` | 注册子命令 |
| `src/controllers/cli.py` | `_cmd_uninstall()` + dispatch 项 + usage 文本 |
| `completion/`（3 个）× `src/agent_skill_manager/completion/`（3 个） | 补 `uninstall` 到命令列表 |
| `README.md` / `README.en.md` / `SKILL.md` | 命令表加一行 |
| `CHANGELOG.md` | Unreleased 段落加条目 |

命令数 22 → 23；README 里的 `22 commands` 由 `release.py --sync-numbers` 自动改写，不需要手改。

### service 接口

```python
def build_plan(central: Path | None = None, products: Any = None) -> dict:
    """只读扫描：返回可 JSON 序列化的计划。"""

def apply_plan(plan: dict, *, verbose: bool = True) -> dict:
    """执行计划里的删除动作，返回结果。"""
```

计划结构：

```json
{
  "central": {"path": "...", "skills": 8, "kept": true},
  "distribution": {"name": "skillshuttle", "version": "1.0.2", "mode": "pip"},
  "uninstall_command": "pip uninstall skillshuttle",
  "links":    [{"product": "autoclaw2", "path": "...", "target": "..."}],
  "kept":     [{"product": "trae", "path": "...", "reason": "real directory"}],
  "removed":  []
}
```

`reason` 取值：`real directory` / `link outside the central repository` / `unreadable target`。

## 7. 测试

- **分类**：托管链接被识别；指向别处的链接不识别；真实目录不识别；死链归「保留」
- **执行**：只删托管链接；真实目录与外部链接原样保留；幂等（第二遍无待删项也不报错）
- **CLI**：`--dry-run` 不动文件；`--yes` 跳过提示；`--json` 输出可解析且不改文件；EOF（无 TTY）视为取消
- **回归**：`release.py --check` 数字同步；全量 pytest / ruff / mypy 绿

## 8. 不做的事（YAGNI）

不删中央仓库、不提供 `--purge`、不自动执行 pip 卸载、不起后台派生进程、不碰真实目录、
不改 `remove` / `adopt` / `upgrade` 的现有行为、不给 `uninstall` 加「卸载后再装」等组合功能。
