"""Render the README, full changelog, JSON feed and a dependency-free website."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html
import json
from pathlib import Path
import re

CHINA = timezone(timedelta(hours=8))
ARCHES = ("x64", "x86")
DOWNLOAD_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M5 16v4h14v-4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
DETAIL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="m9 5 7 7-7 7" stroke-linecap="round" stroke-linejoin="round"/></svg>'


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


def file_modified(record: dict) -> datetime | None:
    """Use the newest valid Last-Modified among this version's available files."""
    dates = []
    for asset in record.get("assets", {}).values():
        if asset.get("status") != "available" or not asset.get("last_modified"):
            continue
        try:
            date = parsedate_to_datetime(asset["last_modified"])
            if date.tzinfo is not None:
                dates.append(date.astimezone(CHINA))
        except (TypeError, ValueError, OverflowError):
            continue
    return max(dates) if dates else None


def file_time(record: dict) -> str:
    date = file_modified(record)
    return date.strftime("%Y-%m-%d %H:%M") if date else "时间未提供"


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
        return f'<span class="unavailable">{arch} 暂未发现</span>'
    label = html.escape(f"下载影刀 {record['version']} {arch} 官方安装包", quote=True)
    return (f'<a class="download" href="{html.escape(asset["url"], quote=True)}" '
            f'aria-label="{label}">{DOWNLOAD_ICON}<span class="asset-arch">{arch}</span>'
            f'<span class="file-size">{format_size(asset.get("size_bytes"))}</span></a>')


def version_rows(records: list[dict]) -> str:
    rows = []
    for index, record in enumerate(records):
        version = record["version"]
        row_id = anchor(version)
        has_notes = bool(record.get("changelog"))
        date = file_modified(record)
        timestamp = (f'<time datetime="{date.isoformat()}">{file_time(record)}</time>'
                     if date else '<span class="missing-time">时间未提供</span>')
        note_summary = html.escape(summary(record), quote=True)
        detail_label = html.escape(f"展开 {version} 更新日志", quote=True)
        details = html.escape(record.get("changelog") or "该版本暂无公开更新日志。")
        rows.append(f'''<article class="version-row{' latest-entry' if index == 0 else ''}" id="{row_id}" data-version="{version}" data-notes="{'yes' if has_notes else 'no'}" data-x64="{str(available(record, 'x64')).lower()}" data-x86="{str(available(record, 'x86')).lower()}" aria-labelledby="title-{row_id}">
<span class="timeline-node" aria-hidden="true"></span>
<div class="version-card"><div class="version-header">
<div class="version-meta"><h3 id="title-{row_id}"><button class="version-toggle" type="button" aria-label="{detail_label}" aria-expanded="true" aria-controls="notes-{row_id}">{version}</button></h3>{'<span class="latest-badge">最新</span>' if index == 0 else ''}{timestamp}<span class="expand-indicator" aria-hidden="true">{DETAIL_ICON}</span></div>
<p class="version-summary">{note_summary}</p>
<div class="entry-bottom"><div class="asset-group">{html_asset(record, 'x64')}{html_asset(record, 'x86')}</div><span class="expand-hint" aria-hidden="true">更新日志</span></div>
</div>
<div class="notes-panel" id="notes-{row_id}" role="region" aria-labelledby="title-{row_id}"><div class="notes-clip"><div class="notes-content"><div class="notes-heading"><h4>更新日志</h4>{'<a href="https://www.yingdao.com/version/" target="_blank" rel="noopener noreferrer">查看原文 ↗</a>' if has_notes else ''}</div><pre>{details}</pre><a class="permalink" href="#{row_id}">链接到此版本 ↗</a></div></div></div>
</div></article>''')
    return "\n".join(rows)


def readme(catalog: dict, config: dict) -> str:
    repo, site = config["repository"], config["site_url"]
    records = catalog["versions"]
    packages = sum(available(record, arch) for record in records for arch in ARCHES)
    rows = []
    for record in records[:5]:
        date = file_time(record)
        note = summary(record).replace("|", "\\|")
        rows.append(f"| [{record['version']}]({site}#{anchor(record['version'])}) | {date} | {markdown_asset(record, 'x64')} | {markdown_asset(record, 'x86')} | [{note}]({site}#{anchor(record['version'])}) |")
    table = "\n".join(rows)
    return f'''# ShadowBot-version

影刀 ShadowBot Windows 历史版本目录。收录 x64 / x86 安装包地址、文件大小和官方更新说明，下载按钮直达官方服务器。

[![每小时更新](https://github.com/{repo}/actions/workflows/update.yml/badge.svg)](https://github.com/{repo}/actions/workflows/update.yml)

**[查看全部版本与更新日志 →]({site})** · [完整 Markdown 列表](CHANGELOG.md) · [JSON 数据](data/versions.json)

## 最近 5 次版本更新

最后检测：**{local_time(catalog.get('checked_at'))}（北京时间）** · 已收录 **{len(records)}** 个版本 / **{packages}** 个可用安装包。

| 版本 | 时间（UTC+8） | Windows x64 | Windows x86 | 更新说明 |
| --- | --- | --- | --- | --- |
{table}

完整收录列表请访问 **[GitHub Pages 版本目录]({site})**，支持版本搜索、架构筛选和展开更新日志。未提供公开日志的版本会明确标注。

收录范围为 **5.0.0 及以上版本**，每小时自动更新。安装包直接来自影刀官方服务器，本仓库仅维护版本信息，不存储安装包。

本站为社区整理的版本目录，与影刀官方无隶属关系。安装包归原厂所有；本仓库原创代码采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)。第三方组件保留各自的许可证与版权声明。
'''


def changelog(catalog: dict, config: dict) -> str:
    parts = ["# 已收录的全部版本", "", f"[打开完整网页]({config['site_url']}) · 最后检测：{local_time(catalog.get('checked_at'))}（北京时间）", ""]
    for record in catalog["versions"]:
        parts.extend([f"## {record['version']}", "", f"{file_time(record)}（UTC+8）", "",
                      f"- Windows x64：{markdown_asset(record, 'x64')}", f"- Windows x86：{markdown_asset(record, 'x86')}", "",
                      "```text", record.get("changelog") or "该版本暂无公开更新说明。", "```", ""])
    return "\n".join(parts)


def render_all(root: Path, catalog: dict, config: dict) -> None:
    records = catalog["versions"]
    packages = sum(available(record, arch) for record in records for arch in ARCHES)
    latest_x64 = next((record["assets"]["x64"] for record in records if available(record, "x64")), None)
    latest_download = (f'<a class="button primary" href="{html.escape(latest_x64["url"], quote=True)}">{DOWNLOAD_ICON}下载最新 x64</a>') if latest_x64 else ''
    substitutions = {
        "REPOSITORY_URL": "https://github.com/" + config["repository"],
        "LATEST_VERSION": records[0]["version"] if records else "等待首次检测",
        "VERSION_COUNT": str(len(records)), "PACKAGE_COUNT": str(packages),
        "CHECKED_AT": local_time(catalog.get("checked_at")),
        "CHECKED_TIME": local_time(catalog.get("checked_at"), "%H:%M"),
        "CHECKED_DATE": local_time(catalog.get("checked_at"), "%Y-%m-%d"),
        "VERSION_ROWS": version_rows(records),
        "LATEST_DOWNLOAD": latest_download,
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
