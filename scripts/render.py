"""Render the README, full changelog, JSON feed and a dependency-free website."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import html
import json
from pathlib import Path
import re

CHINA = timezone(timedelta(hours=8))
ARCHES = ("x64", "x86")
DOWNLOAD_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M5 16v4h14v-4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
DETAIL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>'


def format_size(value) -> str:
    if value is None:
        return "大小未知"
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    raise AssertionError("unreachable")


def local_time(value: str | None, pattern: str = "%Y-%m-%d %H:%M") -> str:
    if not value:
        return "尚未检测"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(CHINA).strftime(pattern)
    except ValueError:
        return value


def anchor(version: str) -> str:
    return "v" + version.replace(".", "-")


def available(record: dict, arch: str) -> bool:
    return record.get("assets", {}).get(arch, {}).get("status") == "available"


def summary(record: dict) -> str:
    notes = record.get("changelog", "")
    if not notes:
        return "暂无公开更新说明"
    lines = [line.strip() for line in notes.splitlines() if line.strip()]
    feature = next((re.sub(r"^\d+[.、]\s*", "", line) for line in lines if re.match(r"^\d+[.、]", line)), "官方更新说明")
    return feature[:53] + ("…" if len(feature) > 53 else "")


def markdown_asset(record: dict, arch: str) -> str:
    asset = record.get("assets", {}).get(arch, {})
    if not available(record, arch):
        return "暂未发现"
    return f"[下载 · {format_size(asset.get('size_bytes'))}]({asset['url']})"


def html_asset(record: dict, arch: str) -> str:
    asset = record.get("assets", {}).get(arch, {})
    if not available(record, arch):
        return '<span class="unavailable">暂未发现</span>'
    label = html.escape(f"下载影刀 {record['version']} {arch} 官方安装包", quote=True)
    return (f'<div class="asset"><span class="file-size" title="{asset.get("size_bytes", "")} 字节">'
            f'{format_size(asset.get("size_bytes"))}</span><a class="download" href="{html.escape(asset["url"], quote=True)}" '
            f'aria-label="{label}">{DOWNLOAD_ICON}<span>下载</span></a></div>')


def version_rows(records: list[dict]) -> str:
    rows = []
    for index, record in enumerate(records):
        version = record["version"]
        row_id = anchor(version)
        has_notes = bool(record.get("changelog"))
        date = record.get("published_at") or local_time(record.get("first_seen_at"), "%Y-%m-%d")
        date_label = "官方发布日期" if record.get("published_at") else "首次收录"
        source = "官网记录" if "official-list" in record.get("sources", []) else "链接发现"
        note_summary = html.escape(summary(record), quote=True)
        detail_label = html.escape(f"查看 {version} 的{'更新日志' if has_notes else '版本详情'}", quote=True)
        rows.append(f'''<tr class="version-row" id="{row_id}" data-version="{version}" data-notes="{'yes' if has_notes else 'no'}" data-x64="{str(available(record, 'x64')).lower()}" data-x86="{str(available(record, 'x86')).lower()}">
<td class="version-cell"><div class="version-title"><a href="#{row_id}">{version}</a>{'<span class="latest-badge">最新发现</span>' if index == 0 else ''}</div><span class="source-label">{source}</span></td>
<td class="date-cell"><time>{html.escape(date)}</time><span class="cell-caption">{date_label}</span></td>
<td class="asset-cell" data-label="Windows x64">{html_asset(record, 'x64')}</td>
<td class="asset-cell" data-label="Windows x86">{html_asset(record, 'x86')}</td>
<td class="notes-cell"><div><span class="notes-summary" title="{note_summary}">{note_summary}</span><button class="icon-button notes-toggle" type="button" aria-label="{detail_label}" title="{detail_label}" aria-expanded="false" aria-controls="notes-{row_id}">{DETAIL_ICON}</button></div></td>
</tr>''')
        details = html.escape(record.get("changelog") or "该版本暂无公开更新说明。安装包地址与大小已通过官方链接探测收录。")
        assets = record.get("assets", {})
        modified = " · ".join(f"{arch}: {asset.get('last_modified') or '未提供'}" for arch, asset in assets.items() if asset.get("status") == "available")
        rows.append(f'''<tr class="notes-row" id="notes-{row_id}" hidden><td colspan="5"><div class="notes-content"><div class="notes-heading"><h3>{version} · {'官方更新说明' if has_notes else '版本详情'}</h3>{'<a href="https://www.yingdao.com/version/" target="_blank" rel="noopener noreferrer">官网日志 ↗</a>' if has_notes else ''}</div><pre>{details}</pre><p class="notes-meta">首次收录：{local_time(record.get('first_seen_at'))}（北京时间）<br>服务器文件修改时间：{html.escape(modified or '未提供')}</p></div></td></tr>''')
    return "\n".join(rows)


def readme(catalog: dict, config: dict) -> str:
    repo, site = config["repository"], config["site_url"]
    records = catalog["versions"]
    packages = sum(available(record, arch) for record in records for arch in ARCHES)
    rows = []
    for record in records[:5]:
        date = record.get("published_at") or "未公开"
        note = summary(record).replace("|", "\\|")
        rows.append(f"| [{record['version']}]({site}#{anchor(record['version'])}) | {date} | {markdown_asset(record, 'x64')} | {markdown_asset(record, 'x86')} | [{note}]({site}#{anchor(record['version'])}) |")
    table = "\n".join(rows)
    bases = catalog.get("bases", {})
    history = catalog.get("history_scan")
    history_line = (f"历史补扫：**{history['lower_bound']} → {history['upper_bound']}**（次版本、补丁号均不超过 {history['max_patch']}），"
                    f"x64 / x86 已检查 **{history.get('checked_links', sum(history['counts'].values())):,} / {history['installer_links']:,}** 条候选链接；可用 **{history['counts']['available']}**，"
                    f"不存在 **{history['counts']['not_found']:,}**，待复查 **{history['counts']['error']}**。"
                    f"{'本范围已完成。' if history['complete'] else '尚未完成全部范围。'}") if history else "历史补扫尚未汇总，请查看 [历史扫描任务](https://github.com/" + repo + "/actions/workflows/history.yml)。"
    return f'''# ShadowBot-version

影刀 ShadowBot Windows 历史版本目录。收录 x64 / x86 安装包地址、文件大小和官方更新说明，下载按钮直达官方服务器。

[![每小时更新](https://github.com/{repo}/actions/workflows/update.yml/badge.svg)](https://github.com/{repo}/actions/workflows/update.yml)

**[查看全部版本与更新日志 →]({site})** · [完整 Markdown 列表](CHANGELOG.md) · [JSON 数据](data/versions.json)

## 最近 5 次版本更新

最后检测：**{local_time(catalog.get('checked_at'))}（北京时间）** · 已收录 **{len(records)}** 个版本 / **{packages}** 个可用安装包。

| 版本 | 官方发布日期 | Windows x64 | Windows x86 | 更新说明 |
| --- | --- | --- | --- | --- |
{table}

完整收录列表请访问 **[GitHub Pages 版本目录]({site})**，支持版本搜索、架构筛选和展开更新日志。未提供公开日志的版本会明确标注。

{history_line}

## 自动检测方式

- GitHub Actions 按每小时整点（`0 * * * *`）的计划运行，也支持在 Actions 页面手动触发。计划任务可能受 GitHub 队列影响延后。
- 读取官网公开版本列表，另按版本范围从高到低探测，覆盖列表之外的可下载安装包。
- x64 / x86 独立保存最高已发现版本。当前基准：x64 **{bases.get('x64', config['initial_version'])}**；x86 **{bases.get('x86', config['initial_version'])}**。
- 以 `6.4.14` 为例，默认依次探测 `6.5.14 → 6.5.0`、`6.4.99 → 6.4.15`。补丁号上限默认 99，可在 `config.json` 修改；不会自动跨主版本。
- 不下载完整安装包，不上传或镜像安装包。仅请求响应头和开头 2 字节，记录地址、大小、修改时间与可访问状态；不等同于完整文件或数字签名验证。
- 完整范围补扫使用 [Scan historical versions](https://github.com/{repo}/actions/workflows/history.yml) 工作流，按主版本分片，从高到低探测，保存检查点并自动汇总到网站。默认从 1.0.0 到当前最高已发现版本，次版本、补丁号各 0～99；通过 `history_scan` 调整。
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
'''


def changelog(catalog: dict, config: dict) -> str:
    parts = ["# 已收录的全部版本", "", f"[打开完整网页]({config['site_url']}) · 最后检测：{local_time(catalog.get('checked_at'))}（北京时间）", ""]
    for record in catalog["versions"]:
        parts.extend([f"## {record['version']}", "", f"官方发布日期：{record.get('published_at', '未公开')} · 首次收录：{local_time(record.get('first_seen_at'))}（北京时间）", "",
                      f"- Windows x64：{markdown_asset(record, 'x64')}", f"- Windows x86：{markdown_asset(record, 'x86')}", "",
                      "```text", record.get("changelog") or "该版本暂无公开更新说明。", "```", ""])
    return "\n".join(parts)


def render_all(root: Path, catalog: dict, config: dict) -> None:
    records = catalog["versions"]
    packages = sum(available(record, arch) for record in records for arch in ARCHES)
    history = catalog.get("history_scan", {})
    counts = history.get("counts", {})
    pending = catalog.get("last_scan", {}).get("pending_retries", 0)
    latest_x64 = next((record["assets"]["x64"] for record in records if available(record, "x64")), None)
    latest_download = (f'<a class="button primary" href="{html.escape(latest_x64["url"], quote=True)}">{DOWNLOAD_ICON}下载最新 x64</a>') if latest_x64 else ''
    bases = catalog.get("bases", {})
    substitutions = {
        "REPOSITORY_URL": "https://github.com/" + config["repository"],
        "LATEST_VERSION": records[0]["version"] if records else "等待首次检测",
        "VERSION_COUNT": str(len(records)), "PACKAGE_COUNT": str(packages),
        "CHECKED_AT": local_time(catalog.get("checked_at")),
        "CHECKED_TIME": local_time(catalog.get("checked_at"), "%H:%M"),
        "CHECKED_DATE": local_time(catalog.get("checked_at"), "%Y-%m-%d"),
        "VERSION_ROWS": version_rows(records),
        "SCAN_STATUS": "增量检测完成" if not pending else "部分链接等待复查",
        "SCAN_CLASS": "success" if not pending else "warning",
        "BASE_X64": bases.get("x64", config["initial_version"]),
        "BASE_X86": bases.get("x86", config["initial_version"]),
        "LATEST_DOWNLOAD": latest_download,
        "HISTORY_RANGE": f"{history.get('lower_bound', '1.0.0')} → {history.get('upper_bound', records[0]['version'] if records else config['initial_version'])}",
        "HISTORY_STATUS": ("本范围已完成 · " if history.get("complete") else "尚未完成 · ") + local_time(history.get("checked_at")) if history else "等待首次汇总",
        "HISTORY_COUNTS": (f"{history['candidate_versions']:,} 个候选版本 · 已检查 {history.get('checked_links', sum(counts.values())):,} / {history['installer_links']:,} 条链接 · 可用 {counts.get('available', 0):,} · 不存在 {counts.get('not_found', 0):,} · 待复查 {counts.get('error', 0):,}") if history else "结果将在分片扫描完成后汇总",
    }
    page = (root / "site/template.html").read_text(encoding="utf-8")
    for key, value in substitutions.items():
        page = page.replace("{{" + key + "}}", value if key in ("VERSION_ROWS", "LATEST_DOWNLOAD") else html.escape(value, quote=True))
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs/index.html").write_text(page, encoding="utf-8")
    (root / "docs/versions.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "docs/.nojekyll").touch()
    (root / "README.md").write_text(readme(catalog, config), encoding="utf-8")
    (root / "CHANGELOG.md").write_text(changelog(catalog, config), encoding="utf-8")
