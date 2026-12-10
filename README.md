# ShadowBot-version

影刀 ShadowBot Windows 历史版本目录。收录 x64 / x86 安装包地址、文件大小和官方更新说明，下载按钮直达官方服务器。

[![每小时更新](https://github.com/GuoKe416/ShadowBot-version/actions/workflows/update.yml/badge.svg)](https://github.com/GuoKe416/ShadowBot-version/actions/workflows/update.yml)

**[查看全部版本与更新日志 →](https://guoke416.github.io/ShadowBot-version/)** · [完整 Markdown 列表](CHANGELOG.md) · [JSON 数据](data/versions.json)

## 最近 5 次版本更新

最后检测：**2026-12-10 13:43（北京时间）** · 已收录 **26** 个版本 / **52** 个可用安装包。

| 版本 | 官方发布日期 | Windows x64 | Windows x86 | 更新说明 |
| --- | --- | --- | --- | --- |
| [6.4.14](https://guoke416.github.io/ShadowBot-version/#v6-4-14) | 2026-12-08 | [下载 · 701.9 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.4.14-x64.exe) | [下载 · 680.2 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.4.14-x86.exe) | [AI 流程助手支持查看修改前后的变更，帮助你快速了解流程调整内容。](https://guoke416.github.io/ShadowBot-version/#v6-4-14) |
| [6.3.39](https://guoke416.github.io/ShadowBot-version/#v6-3-39) | 2026-10-29 | [下载 · 700.7 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.39-x64.exe) | [下载 · 679.1 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.39-x86.exe) | [AI 搭建流程升级为「AI 流程助手」：支持修改可视化指令、全局编辑多个流程等，快来体验吧。](https://guoke416.github.io/ShadowBot-version/#v6-3-39) |
| [6.3.34](https://guoke416.github.io/ShadowBot-version/#v6-3-34) | 2026-10-16 | [下载 · 700.5 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.34-x64.exe) | [下载 · 679.0 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.34-x86.exe) | [AI 搭建流程升级为「AI 流程助手」：支持修改可视化指令、全局编辑多个流程等，快来体验吧。](https://guoke416.github.io/ShadowBot-version/#v6-3-34) |
| [6.3.31](https://guoke416.github.io/ShadowBot-version/#v6-3-31) | 未公开 | [下载 · 700.4 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.31-x64.exe) | [下载 · 678.9 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.31-x86.exe) | [暂无公开更新说明](https://guoke416.github.io/ShadowBot-version/#v6-3-31) |
| [6.3.27](https://guoke416.github.io/ShadowBot-version/#v6-3-27) | 未公开 | [下载 · 700.3 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.27-x64.exe) | [下载 · 678.8 MiB](https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.3.27-x86.exe) | [暂无公开更新说明](https://guoke416.github.io/ShadowBot-version/#v6-3-27) |

完整收录列表请访问 **[GitHub Pages 版本目录](https://guoke416.github.io/ShadowBot-version/)**，支持版本搜索、架构筛选和展开更新日志。未提供公开日志的版本会明确标注。

历史补扫：**1.0.0 → 6.4.14**（次版本、补丁号均不超过 99），x64 / x86 已检查 **52,330 / 100,830** 条候选链接；可用 **50**，不存在 **52,258**，待复查 **22**。尚未完成全部范围。

## 自动检测方式

- GitHub Actions 按每小时整点（`0 * * * *`）的计划运行，也支持在 Actions 页面手动触发。计划任务可能受 GitHub 队列影响延后。
- 读取官网公开版本列表，另按版本范围从高到低探测，覆盖列表之外的可下载安装包。
- x64 / x86 独立保存最高已发现版本。当前基准：x64 **6.4.14**；x86 **6.4.14**。
- 以 `6.4.14` 为例，默认依次探测 `6.5.14 → 6.5.0`、`6.4.99 → 6.4.15`。补丁号上限默认 99，可在 `config.json` 修改；不会自动跨主版本。
- 不下载完整安装包，不上传或镜像安装包。仅请求响应头和开头 2 字节，记录地址、大小、修改时间与可访问状态；不等同于完整文件或数字签名验证。
- 完整范围补扫使用 [Scan historical versions](https://github.com/GuoKe416/ShadowBot-version/actions/workflows/history.yml) 工作流，按主版本分片，从高到低探测，保存检查点并自动汇总到网站。默认从 1.0.0 到当前最高已发现版本，次版本、补丁号各 0～99；通过 `history_scan` 调整。
- 历史工作流默认断点续扫；重新检查已完成链接时勾选 `restart`。局部补扫仍可用 `backfill_ranges` 和 `backfill`。已发现安装包每 24 小时复查一次；失败组合保留重试。

## 本地运行

仅需 Python 3.10+，无第三方依赖：

```bash
python -B -m unittest discover -s tests -v
python -B scripts/update.py
python -B scripts/update.py --backfill
python -B scripts/history.py --major 6
python -B scripts/history.py --merge .state/history
python -B scripts/update.py --render-only
```

`data/versions.json` 是公开版本索引，`.state/probe.json` 保存探测基准和待重试组合，`.state/history/` 保存历史分片的已检查链接与断点。`docs/` 为自动生成的 GitHub Pages 网站。

官网列表不是完整历史清单；本仓库展示的是已收录、已探测的版本。基准以下补发的旧包需通过历史补扫重新发现。文件名版本来自官方下载路径；无官方发布日期时不会用文件修改时间冒充发布日期。

本站为社区整理的版本目录，与影刀官方无隶属关系。安装包归原厂所有；本仓库代码采用 [MIT License](LICENSE)。
