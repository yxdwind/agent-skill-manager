# 从 0.x 升级到 skillshuttle 1.0 完整指南

> 面向所有正在使用 `cn-skill-sync`（命令 `askill`）0.x 版本的用户。
> 1 分钟完成升级；**你的所有技能、配置、数据一个都不会丢**。

---

## TL;DR（三条命令）

```bash
pip uninstall cn-skill-sync
pip install skillshuttle
skillshuttle version        # 应显示 skillshuttle v1.0.1
```

---

## 发生了什么（30 秒读完）

2026-12-05 起，项目统一为单一品牌 **skillshuttle**：

| 名称 | 之前（0.x 时代） | 现在（1.x） |
|------|------------------|-------------|
| PyPI 安装包 | `cn-skill-sync` | `skillshuttle` |
| GitHub 仓库 | `yxdwind/agent-skill-manager` | [`yxdwind/skillshuttle`](https://github.com/yxdwind/skillshuttle) |
| CLI 主命令 | `askill` | `skillshuttle`（**`askill` 保留为永久别名**） |

**为什么不能直接升级**：PyPI 包名无法重命名。旧包 `cn-skill-sync` 已冻结在 0.31.0 不再发版，新功能只发布在 `skillshuttle` 包里。所以需要卸旧装新——一次性动作，之后恢复正常的 `skillshuttle upgrade` 自升级体验。

## 升级后什么不变（资产安全声明）

- ✅ 中央仓库 `~/.agents/skills/` 原样保留
- ✅ 14 个国产 AI Agent 产品的链接/junction 原样保留
- ✅ 配置文件原样保留（`.askill-sources.json`、`.askill-adoptions.json`、`askill-manifest.json`——文件名继续沿用，保证团队/多机兼容）
- ✅ 你已安装的所有技能原样保留
- ✅ `askill` 命令继续可用（与 `skillshuttle` 等价的永久别名，旧脚本、CI、肌肉记忆零破坏）

---

## 分场景升级步骤

### 场景 A：pip 安装（最常见）

```bash
pip uninstall cn-skill-sync
pip install skillshuttle
```

> Windows 提示 `askill.exe` 被占用/锁定：先关闭所有正在运行 `askill watch` 的终端窗口再执行。

### 场景 B：pipx 安装

```bash
pipx uninstall cn-skill-sync
pipx install skillshuttle
```

### 场景 C：uv tool 安装

```bash
uv tool uninstall cn-skill-sync
uv tool install skillshuttle
```

（不要用 `uv tool upgrade cn-skill-sync`——旧包已冻结，升不出新东西。）

### 场景 D：源码安装（git clone）

```bash
cd <你的仓库目录>
git remote set-url origin git@github.com:yxdwind/skillshuttle.git   # 或 https，旧地址也会自动重定向
git pull
pip install -e .
```

### 场景 E：全新用户

跳过升级，直接：

```bash
pip install skillshuttle
```

---

## 升级后验证清单（30 秒）

```bash
skillshuttle version        # 期望：skillshuttle v1.0.1
askill version              # 期望：同上（别名验证）
skillshuttle doctor --json  # 期望：机器体检通过（或仅有历史遗留 WARN）
skillshuttle status         # 期望：14 个产品的技能矩阵和升级前一致
```

四条全过，升级完成。

---

## 回滚（万一需要）

旧包仍在 PyPI 上，随时可回：

```bash
pip uninstall skillshuttle
pip install cn-skill-sync==0.31.0
```

回滚后一切回到 0.x 时代的行为（命令 `askill`），已同步的技能不受任何影响。但我们不建议长期停留：0.31.0 之后的所有修复与功能只在 `skillshuttle` 包发布。

---

## FAQ

**Q1：我跑了 `askill upgrade`，它说"已是最新"，是骗我吗？**
不是。0.x 版本的自升级逻辑只检查旧包名 `cn-skill-sync`——它永远停在了 0.31.0。这正是本指南存在的原因：改名升级必须手动卸旧装新一次。装完 1.x 后，`skillshuttle upgrade` 恢复正常自升级。

**Q2：`pip install skillshuttle` 之前需要先卸载旧版吗？**
强烈建议（见各场景步骤）。不卸也能装，但两个包会同时存在、竞争同一个 `askill` 命令入口，行为不可预期。

**Q3：`pip uninstall cn-skill-sync` 提示 "not installed" 但命令还在？**
你可能装过多次/多用户安装。再跑一次卸载直到提示 not installed；或用 `pip list | findstr skill`（Windows）/ `pip list | grep skill`（macOS/Linux）确认残留位置后针对性清理。

**Q4：我的团队用 `install --manifest` 对齐多机，清单文件要改吗？**
不用。`askill-manifest.json` 文件名与格式在 1.x 中完全兼容。

**Q5：文档/文章里的 `askill xxx` 命令还能用吗？**
能。`askill` 是永久别名，所有旧命令写法继续有效——只是新文档统一用 `skillshuttle`。

**Q6：为什么选 skillshuttle 这个名字？**
`askill` 在 PyPI 上早已被一个无关项目占用（所以以前 README 才有"不要 pip install askill"的警告）。skillshuttle 在 PyPI 与 GitHub 上均可注册，且含义直观：把技能从中央仓库"穿梭"投递到每个 AI Agent 产品。

---

## English Quick Guide

```bash
pip uninstall cn-skill-sync
pip install skillshuttle
skillshuttle version          # → skillshuttle v1.0.1
```

The project is now unified as **skillshuttle**: PyPI package `skillshuttle` (the old `cn-skill-sync` is frozen at 0.31.0), GitHub repo [`yxdwind/skillshuttle`](https://github.com/yxdwind/skillshuttle) (old URLs 301-redirect), and the CLI accepts both `skillshuttle` (primary) and `askill` (permanent alias). Your central repo (`~/.agents/skills/`), all product links, config files and installed skills are untouched. Rollback: `pip install cn-skill-sync==0.31.0`.

---

*适用于：cn-skill-sync 0.8 ~ 0.31.0 → skillshuttle 1.0.1+ · 2026-12-05 · 有问题请[提 issue](https://github.com/yxdwind/skillshuttle/issues)*
