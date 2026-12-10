#!/usr/bin/env python3
"""Resumable, bounded historical scans. Store metadata only, never installer bodies."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys

if __package__:
    from .probe import ARCHITECTURES, ProbeClient, Version, atomic_json, utc_now
    from .update import merge_probe
    from .render import render_all
else:
    from probe import ARCHITECTURES, ProbeClient, Version, atomic_json, utc_now
    from update import merge_probe
    from render import render_all

ROOT = Path(__file__).resolve().parent.parent


def historical_versions(major: int, upper: Version, settings: dict) -> list[Version]:
    if not settings["start_major"] <= major <= upper.major:
        return []
    return [version
            for minor in range(settings["max_minor"], -1, -1)
            for patch in range(settings["max_patch"], -1, -1)
            if (version := Version(major, minor, patch)) <= upper]


def upper_bound(config: dict, state: dict) -> Version:
    return max(Version.parse(value) for value in [config["initial_version"], *state.get("bases", {}).values()])


def scan_major(root: Path, major: int, restart: bool = False, client=None) -> dict:
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    state = json.loads((root / ".state/probe.json").read_text(encoding="utf-8"))
    settings = config["history_scan"]
    upper = upper_bound(config, state)
    if not settings["start_major"] <= major <= upper.major:
        raise ValueError(f"Major version {major} is outside the configured history range")
    path = root / f".state/history/{major}.json"
    signature = {"download_base_url": config["download_base_url"], "major": major,
                 "max_minor": settings["max_minor"], "max_patch": settings["max_patch"]}
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() and not restart else {}
    if saved.get("signature") != signature:
        saved = {"schema_version": 1, "signature": signature, "started_at": utc_now(),
                 "not_found": [], "available": {}, "errors": {}}
    missing = set(saved["not_found"])
    available, errors = saved["available"], saved["errors"]
    versions = historical_versions(major, upper, settings)
    pairs = [(version, arch) for version in versions for arch in ARCHITECTURES]
    keys = {f"{version}/{arch}" for version, arch in pairs}
    completed = missing | available.keys()
    todo = [(version, arch) for version, arch in pairs if f"{version}/{arch}" not in completed]
    client = client or ProbeClient(config["download_base_url"], timeout=15,
                                   requests_per_second=settings["requests_per_second_per_shard"], retries=2,
                                   retry_delay=2)

    def checkpoint():
        saved.update({"upper_bound": str(upper), "checked_at": utc_now(), "not_found": sorted(missing),
                      "candidate_versions": len(versions), "installer_links": len(pairs),
                      "counts": {"available": len(keys & available.keys()), "not_found": len(keys & missing),
                                 "error": len(keys & errors.keys())},
                      "complete": keys <= missing | available.keys()})
        atomic_json(path, saved)

    def probe(pair):
        return client.probe(*pair)

    print(f"HISTORY major={major} upper={upper} links={len(pairs)} remaining={len(todo)}", flush=True)
    checkpoint()
    # Retry unresolved pairs in a second pass; valid 404s are never retried here.
    for attempt in range(2):
        if attempt:
            todo = [(version, arch) for version, arch in pairs if f"{version}/{arch}" in errors]
        with ThreadPoolExecutor(max_workers=settings["workers_per_shard"]) as executor:
            # Submit in descending order, but persist each finished request immediately.
            # A slow connection must not hold completed results behind it in memory.
            futures = [executor.submit(probe, pair) for pair in todo]
            for index, future in enumerate(as_completed(futures), 1):
                result = future.result()
                key = f"{result['version']}/{result['architecture']}"
                if result["status"] == "available":
                    available[key] = result
                    errors.pop(key, None)
                    missing.discard(key)
                    print(f"FOUND {key} {result.get('size_bytes')} bytes", flush=True)
                elif result["status"] == "not_found":
                    missing.add(key)
                    errors.pop(key, None)
                else:
                    errors[key] = result
                if index % settings["checkpoint_links"] == 0:
                    checkpoint()
                    print(f"PROGRESS major={major} pass={attempt + 1} {index}/{len(todo)} {saved['counts']}", flush=True)
        checkpoint()
        if not errors:
            break
    print(f"SUMMARY major={major} complete={saved['complete']} {saved['counts']}", flush=True)
    return saved


def merge_history(root: Path, directory: Path) -> dict:
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    catalog_path, state_path = root / "data/versions.json", root / ".state/probe.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    state = json.loads(state_path.read_text(encoding="utf-8"))
    minimum = Version.parse(config.get("minimum_version", f"{config['history_scan']['start_major']}.0.0"))
    records = {record["version"]: record for record in catalog["versions"]
               if Version.parse(record["version"]) >= minimum}
    state["pending"] = {key: item for key, item in state.get("pending", {}).items()
                        if Version.parse(item["version"]) >= minimum}
    for path in sorted(directory.glob("*.json")):
        shard = json.loads(path.read_text(encoding="utf-8"))
        if shard.get("schema_version") != 1 or "signature" not in shard:
            raise ValueError(f"Invalid historical scan shard: {path.name}")
        major = shard["signature"]["major"]
        if major < minimum.major:
            continue
        atomic_json(root / f".state/history/{major}.json", shard)
        for result in [*shard["available"].values(), *shard["errors"].values()]:
            if Version.parse(result["version"]) < minimum:
                continue
            existing = records.get(result["version"], {}).get("assets", {}).get(result["architecture"], {})
            if existing.get("checked_at", "") <= result["checked_at"]:
                merge_probe(records, state, result)
    shards = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((root / ".state/history").glob("*.json"))]
    shards = [shard for shard in shards if shard["signature"]["major"] >= minimum.major]
    upper = max(Version.parse(shard["upper_bound"]) for shard in shards)
    expected = set(range(config["history_scan"]["start_major"], upper.major + 1))
    present = {shard["signature"]["major"] for shard in shards}
    planned_versions = sum(len(historical_versions(major, upper, config["history_scan"])) for major in expected)
    checked_links = sum(sum(shard["counts"].values()) for shard in shards)
    catalog["history_scan"] = {
        "started_at": min(shard["started_at"] for shard in shards),
        "checked_at": max(shard["checked_at"] for shard in shards),
        "lower_bound": f"{config['history_scan']['start_major']}.0.0",
        "upper_bound": str(upper),
        "max_minor": config["history_scan"]["max_minor"], "max_patch": config["history_scan"]["max_patch"],
        "architectures": list(ARCHITECTURES),
        "candidate_versions": planned_versions,
        "installer_links": planned_versions * len(ARCHITECTURES),
        "checked_links": checked_links,
        "remaining_links": planned_versions * len(ARCHITECTURES) - checked_links,
        "counts": {status: sum(shard["counts"][status] for shard in shards)
                   for status in ("available", "not_found", "error")},
        "complete": (expected <= present and all(shard["complete"] for shard in shards)
                     and checked_links == planned_versions * len(ARCHITECTURES)),
        "shards": [{key: shard[key] for key in ("signature", "upper_bound", "checked_at", "candidate_versions",
                                                "installer_links", "counts", "complete")} for shard in shards],
    }
    catalog.update({"checked_at": utc_now(), "bases": dict(state["bases"]),
                    "versions": sorted(records.values(), key=lambda row: Version.parse(row["version"]), reverse=True)})
    state["checked_at"] = catalog["checked_at"]
    atomic_json(catalog_path, catalog)
    atomic_json(state_path, state)
    render_all(root, catalog, config)
    print(json.dumps(catalog["history_scan"], ensure_ascii=False), flush=True)
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--major", type=int)
    group.add_argument("--merge", type=Path)
    group.add_argument("--matrix", action="store_true", help="Print major-version shards for GitHub Actions")
    parser.add_argument("--restart", action="store_true", help="Recheck links previously resolved by this shard")
    args = parser.parse_args()
    if args.matrix:
        config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        state = json.loads((ROOT / ".state/probe.json").read_text(encoding="utf-8"))
        print(json.dumps(list(range(upper_bound(config, state).major, config["history_scan"]["start_major"] - 1, -1))))
    elif args.major is not None:
        scan_major(ROOT, args.major, args.restart)
    else:
        merge_history(ROOT, args.merge)
    return 0


if __name__ == "__main__":
    sys.exit(main())
