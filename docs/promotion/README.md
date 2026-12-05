# promotion/ — 推广资产索引（v0.7.0 时期）

> ⚠️ **历史档案，使用前必须更新口径。** 本目录文案写于 2026-09-21（PyPI 首发日），
> 之后项目快速演进，文中多处数字与说法已过时。新内容创作请以
> [marketing/](../../marketing/) 的当前版本为准；本目录仅作复用素材与打法参考。

## 过时口径对照（引用前先替换）

| 文中旧口径 | 当前事实（2026-10） |
|-----------|-------------------|
| 11 个产品 | **15 个产品**（新增 Trae CN、Qoder CN、QwenWork、豆包工作、ZCode 等） |
| `pip install askill` | **`pip install skillshuttle`**（v0.32.0 起包名统一为 skillshuttle，曾用 cn-skill-sync） |
| 76 个测试 | **296 个测试**（三平台矩阵 CI） |
| `docs/demo.svg` 截图 | **`docs/demo.gif`** 动图（另有 social-preview.png 封面） |
| PyPI 版即将上线 | 已上线：https://pypi.org/project/cn-skill-sync/（v0.19.0） |
| 33 个 skill | 本机中央仓库已达 25+ 个公开管理（数字随时间变化，发文前实查） |

## 文件清单

| 文件 | 定位 | 状态 |
|------|------|------|
| [oschina-article.md](oschina-article.md) | OSCHINA 技术文章（架构与工程实践向，含 junction/reparse point/GBK 编码两个实现坑） | 未发布，数字过时需更新后可用 |
| [pypi-guide.md](pypi-guide.md) | PyPI 上架操作记录与后续发版三步流程 | 上架已完成（2026-09-21）；流程仍有效；token 已脱敏 |
| [zai-community-post.md](zai-community-post.md) | Z.ai 社区长帖 + 群聊短版（含「新产品支持 = 回访流量」打法） | 未发布，数字过时需更新后可用 |
| [zhihu-answers.md](zhihu-answers.md) | 知乎 3 个高意图问题方向的答题框架（skill 是什么 / SKILL.md 怎么写 / 工具对比） | 框架仍有效；配套成稿见 [marketing/02-launch-zhihu.md](../../marketing/02-launch-zhihu.md) |

## 与 marketing/ 的分工

- **docs/promotion/**：v0.7.0 时期的框架、打法与操作记录（历史档案）
- **[marketing/](../../marketing/)**：当前版本的成稿与模板（首发文、即刻套件、已发布技能源、新产品官宣模板）

新选题直接从 marketing/ 起稿；本目录仅在需要复用「打法段落」时参考（如
zhihu-answers 的三层解法结构、zai-community-post 的评论区运营策略）。
