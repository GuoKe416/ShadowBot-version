#!/usr/bin/env python3
"""Discover official installer URLs and regenerate the public catalog. No full downloads."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import urllib.request

if __package__:
    from .probe import ARCHITECTURES, ProbeClient, Version, atomic_json, candidate_versions, utc_now
    from .render import render_all
else:
    from probe import ARCHITECTURES, ProbeClient, Version, atomic_json, candidate_versions, utc_now
    from render import render_all


ROOT = Path(__file__).resolve().parent.parent


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden_depth += 1
        if tag in ("br", "p", "div", "li", "h1", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden_depth:
            self.hidden_depth -= 1
        if tag in ("p", "div", "li"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden_depth:
            self.parts.append(data)


def plain_text(value: str) -> str:
    parser = PlainText()
    parser.feed(value)
    lines = [line.strip() for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for index, line in enumerate(lines) if line or (index and lines[index - 1])).strip()


def merge_official_notes(records: dict, rows: list[dict], timestamp: str,
                         minimum: Version = Version(0, 0, 0)) -> set[str]:
    versions = set()
    for row in rows:
        try:
            version = str(Version.parse(str(row.get("clientVersion", ""))))
        except ValueError:
            continue
        if Version.parse(version) < minimum:
            continue
        if row.get("clientType") not in (None, "rpa-win"):
            continue
        versions.add(version)
        record = records.setdefault(version, {"version": version, "first_seen_at": timestamp, "assets": {}, "sources": []})
        if "official-list" not in record["sources"]:
            record["sources"].append("official-list")
        notes = plain_text(str(row.get("description") or row.get("detail") or ""))
        if notes:
            record["changelog"] = notes
            record["changelog_source"] = "https://www.yingdao.com/version/"
        if row.get("publishDate"):
            record["published_at"] = str(row["publishDate"])
    return versions


def stale(asset: dict, now: datetime, hours: float) -> bool:
    try:
        checked = datetime.fromisoformat(asset["checked_at"])
        return (now - checked).total_seconds() >= hours * 3600
    except (KeyError, ValueError, TypeError):
        return True


def build_plan(config: dict, state: dict, records: dict, official_versions: set[str], backfill: bool,
               now: datetime) -> dict[Version, list[str]]:
    pairs: set[tuple[Version, str]] = set()
    for arch in ARCHITECTURES:
        base = Version.parse(state["bases"][arch])
        pairs.update((version, arch) for version in candidate_versions(base, config["minor_lookahead"], config["max_patch"]))
    seeded = official_versions | set(config["seed_versions"]) | {config["initial_version"]}
    for name in seeded:
        version = Version.parse(name)
        for arch in ARCHITECTURES:
            asset = records.get(name, {}).get("assets", {}).get(arch, {})
            if stale(asset, now, config["metadata_refresh_hours"]):
                pairs.add((version, arch))
    for record in records.values():
        for arch, asset in record["assets"].items():
            if arch in ARCHITECTURES and stale(asset, now, config["metadata_refresh_hours"]):
                pairs.add((Version.parse(record["version"]), arch))
    for item in state.get("pending", {}).values():
        pairs.add((Version.parse(item["version"]), item["architecture"]))
    if backfill:
        for window in config["backfill_ranges"]:
            for patch in range(window["start_patch"], window["end_patch"] + 1):
                version = Version(window["major"], window["minor"], patch)
                pairs.update((version, arch) for arch in ARCHITECTURES)
    plan = {}
    minimum = Version.parse(config.get("minimum_version", "0.0.0"))
    for version, arch in sorted(pairs, key=lambda pair: (pair[0], pair[1]), reverse=True):
        if version >= minimum:
            plan.setdefault(version, []).append(arch)
    for arches in plan.values():
        arches.sort(key=ARCHITECTURES.index)
    return plan


def merge_probe(records: dict, state: dict, result: dict) -> bool:
    """Keep failures pending, promote architectures independently, and never fabricate notes."""
    version, arch = result["version"], result["architecture"]
    key = f"{version}/{arch}"
    if result["status"] in ("error", "invalid"):
        state["pending"][key] = {"version": version, "architecture": arch}
        if version in records and arch in records[version]["assets"]:
            records[version]["assets"][arch]["last_probe_error"] = result.get("error", "Probe failed")
        return False
    state["pending"].pop(key, None)
    if result["status"] == "not_found":
        if version in records:
            records[version]["assets"][arch] = result
        return False
    is_new = version not in records or records[version]["assets"].get(arch, {}).get("status") != "available"
    record = records.setdefault(version, {"version": version, "first_seen_at": result["checked_at"], "assets": {}, "sources": []})
    record["assets"][arch] = result
    if "official-link" not in record["sources"]:
        record["sources"].append("official-link")
    if Version.parse(version) > Version.parse(state["bases"][arch]):
        state["bases"][arch] = version
    return is_new


def update(root: Path, backfill: bool = False, render_only: bool = False) -> dict:
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    catalog_path = root / "data/versions.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"schema_version": 1, "versions": []}
    state_path = root / ".state/probe.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {
        "schema_version": 1, "bases": {arch: config["initial_version"] for arch in ARCHITECTURES}, "pending": {}}
    minimum = Version.parse(config.get("minimum_version", "0.0.0"))
    catalog["versions"] = [record for record in catalog["versions"] if Version.parse(record["version"]) >= minimum]
    state["pending"] = {key: item for key, item in state.get("pending", {}).items()
                        if Version.parse(item["version"]) >= minimum}
    if render_only:
        atomic_json(catalog_path, catalog)
        atomic_json(state_path, state)
        render_all(root, catalog, config)
        return catalog

    records = {record["version"]: record for record in catalog["versions"]}
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat(timespec="seconds")
    warnings = []
    official_versions = set()
    try:
        request = urllib.request.Request(config["official_list_url"], headers={"User-Agent": "ShadowBot-version/1.0"})
        with urllib.request.urlopen(request, timeout=25) as response:
            official = json.load(response)
        if official.get("code") != 200 or not isinstance(official.get("data"), list):
            raise ValueError("Official version list returned an unexpected response")
        official_versions = merge_official_notes(records, official["data"], timestamp, minimum)
    except Exception as error:
        warnings.append(f"Official release notes could not be refreshed: {error}")

    bases_before = dict(state["bases"])
    plan = build_plan(config, state, records, official_versions, backfill, now)
    counts = {status: 0 for status in ("available", "not_found", "error", "invalid")}
    new_assets = 0
    client = ProbeClient(config["download_base_url"], requests_per_second=config["requests_per_second"])
    print(f"CHECK bases={bases_before} versions={len(plan)} links={sum(map(len, plan.values()))} backfill={backfill}", flush=True)
    with ThreadPoolExecutor(max_workers=2) as executor:
        for index, (version, architectures) in enumerate(plan.items(), 1):
            futures = [executor.submit(client.probe, version, arch) for arch in architectures]
            for future in futures:
                result = future.result()
                counts[result["status"]] += 1
                new_assets += int(merge_probe(records, state, result))
                if result["status"] == "available":
                    print(f"FOUND {result['version']} {result['architecture']} {result['size_bytes']} bytes", flush=True)
                elif result["status"] in ("error", "invalid"):
                    print(f"::warning::{result['version']} {result['architecture']}: {result.get('error')}", flush=True)
            if index % 20 == 0 or index == len(plan):
                print(f"PROGRESS {index}/{len(plan)}", flush=True)

    catalog.update({
        "checked_at": utc_now(), "bases": dict(state["bases"]),
        "versions": sorted(records.values(), key=lambda record: Version.parse(record["version"]), reverse=True),
        "last_scan": {"started_at": timestamp, "bases_before": bases_before, "bases_after": dict(state["bases"]),
                      "candidate_versions": len(plan), "installer_links": sum(map(len, plan.values())),
                      "counts": counts, "new_assets": new_assets, "pending_retries": len(state["pending"]), "warnings": warnings},
    })
    state["checked_at"] = catalog["checked_at"]
    atomic_json(catalog_path, catalog)
    atomic_json(state_path, state)
    render_all(root, catalog, config)
    for warning in warnings:
        print(f"::warning::{warning}", flush=True)
    print(f"SUMMARY {json.dumps(counts)} new_assets={new_assets} versions={len(records)} bases={state['bases']}", flush=True)
    if counts["available"] + counts["not_found"] == 0 and counts["error"] + counts["invalid"]:
        raise RuntimeError("All installer probes failed; existing catalog has been preserved")
    return catalog


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backfill", action="store_true", help="Also scan the historical ranges in config.json")
    parser.add_argument("--render-only", action="store_true", help="Regenerate the README and website without network calls")
    args = parser.parse_args()
    update(ROOT, args.backfill, args.render_only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
