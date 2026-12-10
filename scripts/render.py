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
        note_summary = html.escape(summary(record), quote=True)
        detail_label = html.escape(f"查看 {version} 的{'更新日志' if has_notes else '版本详情'}", quote=True)
        rows.append(f'''<tr class="version-row" id="{row_id}" data-version="{version}" data-notes="{'yes' if has_notes else 'no'}" data-x64="{str(available(record, 'x64')).lower()}" data-x86="{str(available(record, 'x86')).lower()}">
<td class="version-cell"><div class="version-title"><a href="#{row_id}">{version}</a>{'<span class="latest-badge">最新</span>' if index == 0 else ''}</div></td>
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

收录范围为 **5.0.0 及以上版本**，每小时自动更新。安装包直接来自影刀官方服务器，本仓库仅维护版本信息，不存储安装包。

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
    history_status = ("本范围已完成" if history.get("complete") else
                      f"已遍历 · {counts.get('error', 0)} 条待复查" if history.get("remaining_links") == 0 else
                      "扫描进行中")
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
        "HISTORY_RANGE": f"{history.get('lower_bound', config.get('minimum_version', '5.0.0'))} → {history.get('upper_bound', records[0]['version'] if records else config['initial_version'])}",
        "HISTORY_STATUS": history_status + " · " + local_time(history.get("checked_at")) if history else "等待首次汇总",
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
