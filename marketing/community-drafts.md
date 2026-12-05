# 中文用户群物料预写（QR 占位，建群后即用）

> 用户建好群、拿到二维码后：① 把二维码图片放进 `docs/`（建议命名
> `wechat-group-qr.png`），替换下面两处占位；② README 粘贴第 1 节；
> ③ 发布文章时在尾部加第 2 节；④ 即刻官宣用第 3 节。
> 风格约束：真实数据口径、不夸大（当前 2 stars 不藏）。

---

## 1. README 中文用户群小节（粘贴位置：`支持的产品` 一节之后）

```markdown
## 中文用户群

加入微信群，直接向作者提问题、报故障、聊技能生态：

<p align="center">
  <img src="docs/wechat-group-qr.png" alt="skillshuttle 中文用户群二维码" width="280">
</p>

> 群规一句话：提问请带上 `skillshuttle doctor --json` 的输出（脱敏后），
> 90% 的"装不上"是代理问题，`doctor` 一查便知。
```

---

## 2. 文章尾部邀请块（06/07/08/09 发布时追加到末尾）

```markdown
---
如果你也在多个国产 AI Agent 产品之间同步技能，`pip install skillshuttle`
一条命令把 ~/.agents/skills 变成唯一事实源。

中文用户群：扫码加入（二维码见 GitHub README），报故障请带
`skillshuttle doctor --json` 输出。
```

---

## 3. 即刻建群官宣（发即刻用，⚠️ 数字按发布当天口径改）

```
给 skillshuttle（跨 15 个国产 AI Agent 的技能同步 CLI）建了个中文群。

坦白说：项目现在 2 stars，是个小到不能再小的东西。但功能是完整的——
42 个仓库测试数是实的、PyPI 每个版本都过了 CI 门禁才打 tag、
Windows 的 watch 后端重写到 60 轮压测 0 丢事件。

如果你同时用 AutoClaw / Kimi / Trae / WorkBuddy 这类产品、
被"技能装了 8 份、改 1 处要改 8 次"折磨过，欢迎进群。
进群问题只有一个：你的技能目录现在有几份拷贝？
```

（发布前把「2 stars」改成当天实际值；正文其余数字均可验证。）
