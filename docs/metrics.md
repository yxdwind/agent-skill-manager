# 可观测基线（手工更新，无遥测）

> 建立：2026-11-15　用途：给 `market-analysis-2026-11-15.md` §7 的三情景判断提供**先行指标**，
> 替代没有一手数据支撑的 TAM / 渗透率推测。
> **本项目不内置任何遥测**（与 `PRIVACY.md` 的离线定位一致）；本文件全部数字都来自公开接口，可外部复核。

## 一、2026-11-15 基线

| 指标 | 基线 | 口径 / 注意 |
|------|------|-------------|
| GitHub stars / forks / issues | 2 / 1 / 0 | 瞬时快照 |
| PyPI 非镜像累计下载 | 3,073 | `without_mirrors`，2026-09-21 → 11-14；**仍含 CI 与自测流量** |
| 近 30 天 / 日均 | 1,023 / 36.5 | 同上 |
| 月度分布 | 9月 465 · 10月 1,814 · 11月(至14日) 794 | 同上 |
| 单日峰值 | 245（11-13） | 恰为 0.23/0.24/0.25 三版本发布日 → **峰值由发版自测驱动，非自然增长** |
| skills.sh 收录 | 1 skill / 2 installs | `skills.sh/yxdwind/skillshuttle` |
| 发版节奏 | 25 releases / 53 天 | 0.7.0 (9-21) → 0.25.0 (11-13) |
| 产品 / 命令 / 测试 | 15 / 21 / 396 | `askill products` · `grep -c add_parser` · `pytest -q` |
| 上游国产覆盖 | npx skills 9 行；DSH 7 行 | `scripts/check_upstream_paths.py` 对 2026-11-15 快照 |
| 上游 PR | [vercel-labs/skills#2763](https://github.com/vercel-labs/skills/pull/2763) OPEN | 5 个 agent 定义，见 `docs/upstream/` |

## 二、复现命令（全部只读）

```bash
# GitHub
curl -s https://api.github.com/repos/yxdwind/skillshuttle \
  | python -c "import json,sys; d=json.load(sys.stdin); print(d['stargazers_count'], d['forks_count'], d['open_issues_count'])"

# PyPI 下载量（recent 含镜像，overall 可取 without_mirrors）
curl -s https://pypistats.org/api/packages/cn-skill-sync/recent
curl -s https://pypistats.org/api/packages/cn-skill-sync/overall \
  | python -c "import json,sys; d=json.load(sys.stdin)['data']; print(sum(r['downloads'] for r in d if r['category']=='without_mirrors'))"

# 项目自身
pytest -q
grep -rh "add_parser(" src/controllers/parsers/*.py | wc -l
askill products --json | python -c "import json,sys; print(len(json.load(sys.stdin)))"

# 上游路径覆盖（离线可传 --agents FILE --dsh FILE）
python scripts/check_upstream_paths.py --json
```

## 三、月度记录

| 月份 | 日期 | stars | 非镜像月下载 | 非发版日基线 | skills.sh installs | 上游国产条目 | 备注 |
|------|------|------:|-------------:|--------------|-------------------:|-------------:|------|
| 2026-11 | 11-15 | 2 | 794（至 14 日） | 36.5（含发版） | 2 | 9 | 基线；PR #2763 发出 |
| 2026-11 | 11-16 | — | — | — | 2 | 9 | **PR #2763 被 antfu 关闭**，明确推荐 `.agents/skills` 统一路径 → Bear 信号已观测 [A15]（见 `market-analysis` §7）；同日发布 **v0.26.0** |
| 2026-11 | 11-29 | — | — | — | — | 9 | 发布 **v0.27.0**（opt-in `watch --auto-adopt`：产品侧 skill 自动纳管，2 秒预算 + `.askill-adoptions.json` 账本 + `adopt --undo` 撤销）：release workflow `46207445357` success、PyPI `cn-skill-sync==0.27.0`、GitHub Release `v0.27.0` 已创建；真实 PyPI 干净 venv 实装冒烟通过（CLI 报 0.27.0、15 条路径、21 命令、`auto_adopt` 模块可导入、新 flag 就位）。路径上游化路线不变（PR 仍 CLOSED），本版继续走「机制差异化」 |
| 2026-11 | 11-29 | — | — | — | — | 9 | 发布 **v0.28.0**（一键发版流水线 `scripts/release.py`：版本 bump + 数字口径同步 + changelog 生成 + 门禁 + 等 CI 全绿才打 tag + 发 PyPI + 真实索引实装验证 + 建 GitHub Release；`--check` 已接入 CI 成为「Public numbers in sync」作业）：release workflow `46217353392` success、PyPI `cn-skill-sync==0.28.0`、GitHub Release `v0.28.0` 已创建；真实 PyPI 干净 venv 实装冒烟通过（CLI 报 0.28.0、21 命令、15 产品）|
| 2026-11 | 11-28 | — | — | — | — | 9 | 发布 **v0.26.1**（`askill status` 分组竖排：15 产品挤成 6 字符列时整表切换为每技能一块、按状态归堆、全名不截断；`--json` 不变）；PyPI 0.26.1，GitHub Release 页 12-02 由 backfill 脚本补齐 |
| 2026-11 | 11-28 | — | — | — | — | 9 | 发布 **v0.26.2**（watch Windows 后端整类重写为 OVERLAPPED ReadDirectoryChangesW：启动武装窗口 + debounce 清除竞态两处丢事件，60 轮 stress 11 丢→0 丢）；PyPI 0.26.2，GitHub Release 页 12-02 由 backfill 脚本补齐 |
| 2026-12 | 12-02 | 2 | — | — | 2 | 9 | 发布 **v0.29.0**（`askill upgrade`：CLI 自升级——对比 PyPI（stdlib urllib 零依赖）+ PEP 610 安装方式判定（editable 拒绝→git pull、无 pip venv→uv tool upgrade）+ pip 在同解释器替换；`--check`/`--json`）；同 commit 修 **pytest==9.2.0 pin**（收集数漂移：9.1.x=489/9.2.0=491 同树，数字门禁两端必须同配置）；CI macos runner 两次未起跑被平台取消、`gh run rerun --failed` 后绿；发布路径：门禁→commit/push→CI 绿→手动推 tag（管线官方 fallback）→`--resume` 接力：release workflow `46908753527` success、PyPI 真索引冒烟 ✓、GitHub Release 已建；同日 **backfill 补齐 v0.20.1→v0.26.2 共 8 页 Release**（总 28，v0.20.1 起连续无缺口）；skills.sh installs 实测 2（skills.sh/api/search）|
| 2026-12 | 12-03 | 2 | — | — | 2 | 9 | 发布 **v0.30.0**（平台瘦身：删 TRAE SOLO CN——SOLO Agent 已并入 Trae 统一 Agent（docs.trae.cn changelog 实证）、删 Qoder CN IDE——与 Qoder CN 共目录的纯别名；显示名对齐品牌现状：Kimi Code CLI / 千问办公；Comate note 记 2026-09 组织并入百度搭子）：release workflow `47120709615` success、PyPI `cn-skill-sync==0.30.0`、GitHub Release 已建；13 products / 489 tests |
| 2026-12 | 12-03 | 2 | — | — | 2 | 9 | 发布 **v0.31.0**（加 Qwen Code——阿里开源 CLI `~/.qwen/skills/` 三平台，原生扫 `~/.agents/skills/`，上游 npx skills 已列且路径一致；askill-ops 同步发 1.4.0 对齐 14 平台口径）：release workflow `47127473288` success、PyPI `cn-skill-sync==0.31.0`、GitHub Release 已建；14 products / 489 tests / 22 commands |
| 2026-12 | 12-05 | 2 | — | — | 2 | 9 | **三名统一 skillshuttle + v1.0.0**：GitHub 仓库 agent-skill-manager→yxdwind/skillshuttle（旧 URL 301）、PyPI 包 cn-skill-sync→skillshuttle（旧包冻结 0.31.0）、CLI 主命令 skillshuttle（askill 永久别名）；发 **v1.0.0**（release workflow `47464523177` success、PyPI `skillshuttle==1.0.0`、GitHub Release 已建）；askill-ops 1.5.0 同步口径（`baf78f3`）；50 星评分 Alpha→Beta；首装冒烟双入口 ✓；后续 patch：welcome 版本横幅/产品数残留（9e0698f） |
| 2026-12 | 12-05 | 4 | — | — | 4 | 9 | 发布 **v1.0.1**（post-1.0.0 修复包：prog 按入口名动态 `98093c7`、help/输出残留 askill 清扫 ~219 处 `0ee0b9c`、版本横幅/welcome 14 产品 `ee624ee`/`9e0698f`、CHANGELOG 头部横幅）：release workflow `47483970165` success、PyPI `skillshuttle==1.0.1`、GitHub Release 已建；真装冒烟：banner/usage/别名全对，help 残留仅 manifest 文件名（刻意保留） |
| 2026-12 | 12-05 | 3 | — | — | — | 9 | 发布 **v1.0.2**（数字口径收口：产品徽章 15→14 并纳入 `release.py` 自动同步——徽章（双语 README）/`SKILL.md`/`package.json`/`pyproject.toml`/`docs/promotion/` 四稿共 11 条新规则由 `len(PRODUCTS)` 重写，漂移改由「Public numbers in sync」门禁拦截而非靠人记得；`SKILL.md` 产品表对齐 14 行声明，TRAE SOLO CN / Qoder CN IDE 标注为别名、补回 Qwen Code；宣传图与 README 动图重生成，生成脚本去掉改名前的硬编码项目路径）：release workflow `47504458082` success、CI run `47504333001` success、PyPI `skillshuttle==1.0.2`、GitHub Release `v1.0.2` 已建；真实 PyPI 干净 venv 实装冒烟通过（CLI 报 1.0.2）；14 products / 500 tests / 22 commands |
| 2026-12 | 12-05 | 3 | — | — | — | 9 | 发布 **v1.1.0**（新增 `skillshuttle uninstall`：清掉 skillshuttle 在各产品目录留下的链接——只删能证明指向中央仓库的链接（symlink/junction，死链也算），产品目录里的真实目录与外部链接原样保留并列出，中央仓库与用户自己的 skill 永不触碰；`--dry-run`/`--yes`/`--json`；CLI 本体由命令末尾打印的 `pip uninstall` 指令卸载（Windows 锁着运行中的 .exe，pip 卸自己常失败）。同时收掉三处旧账：usage 文本与三个补全脚本此前漏了 5–6 条命令，现已全覆盖，并加 `tests/test_completion.py` 把「注册的命令 ⊆ 每个用户可见清单」变成 CI 门禁）：release workflow `47531129903` success、CI run `47530969466` success、PyPI `skillshuttle==1.1.0`、GitHub Release `v1.1.0` 已建；真实 PyPI 干净 venv 实装冒烟通过（CLI 报 1.1.0）；14 products / 532 tests / 23 commands |

> 每月更新一行即可。**「非发版日基线」**是关键指标：把发版当天的自测下载剔除后，才能看出真实用户是否增长。
> 若该值连续两月不涨，而上游国产条目数持续上升 → Bear 情景（标准收敛）正在发生，应把重心从路径同步迁到审计/门禁。

## 四、情景先行指标对照

| 信号 | Bear | Base | Bull |
|------|------|------|------|
| 上游国产条目数 | 快速接近 15 | 缓慢补齐 | 本项目成为上游数据源（PR 被合并/引用） |
| 非发版日下载基线 | 持平或下降 | 缓慢上升 | 明显上升 |
| skills.sh installs | 个位数 | 两位数 | 三位数以上 |
| 上游 PR / 引用 | 无回应 | 有 review | 合并 + 第三方引用 `products --json --paths` |

> 这些是**判断依据**，不是预测值。任何数字变化都要回到本文件的复现命令核验，不引用未标注来源的二手数据。
