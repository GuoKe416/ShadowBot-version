#!/usr/bin/env python3
"""Probe public ShadowBot installers without downloading the complete packages."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import threading
import time
import urllib.error
import urllib.request


ARCHITECTURES = ("x64", "x86")
DEFAULT_BASE_URL = "https://winrobot-pub-a-oss.winrobot360.com/client/install"
SCRIPT_DIR = Path(__file__).resolve().parent


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, value: str) -> "Version":
        if not re.fullmatch(r"\d+\.\d+\.\d+", value):
            raise ValueError(f"Expected a three-part version, received {value!r}")
        return cls(*(int(part) for part in value.split(".")))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


def candidate_versions(base: Version, minor_lookahead: int, max_patch: int) -> list[Version]:
    if minor_lookahead < 1 or max_patch < base.patch:
        raise ValueError("minor-lookahead must be >= 1 and max-patch must be >= the base patch")
    upper_minor = base.minor + minor_lookahead
    candidates = []
    for minor in range(upper_minor, base.minor - 1, -1):
        top = base.patch if minor == upper_minor else max_patch
        bottom = base.patch + 1 if minor == base.minor else 0
        candidates.extend(Version(base.major, minor, patch) for patch in range(top, bottom - 1, -1))
    return candidates


def new_state(initial_version: str) -> dict:
    Version.parse(initial_version)
    return {
        "schema_version": 1,
        "bases": {arch: initial_version for arch in ARCHITECTURES},
        "available": {},
        "last_results": {},
        "pending": {},
    }


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class RateLimiter:
    def __init__(self, requests_per_second: float):
        if requests_per_second <= 0:
            raise ValueError("requests-per-second must be positive")
        self.interval = 1.0 / requests_per_second
        self.next_request = 0.0
        self.lock = threading.Lock()

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            wait_seconds = max(0.0, self.next_request - now)
            self.next_request = max(now, self.next_request) + self.interval
        if wait_seconds:
            time.sleep(wait_seconds)


class ProbeClient:
    def __init__(self, base_url: str, timeout: float = 12, requests_per_second: float = 4,
                 retries: int = 1, retry_delay: float = 0.5):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.limiter = RateLimiter(requests_per_second)
        self.retries = retries
        self.retry_delay = retry_delay

    def request(self, url: str, method: str) -> dict:
        """Return response metadata; read at most two bytes for a GET response."""
        headers = {"User-Agent": "ShadowBot-Version-Probe/1.0", "Accept-Encoding": "identity"}
        if method == "GET":
            headers["Range"] = "bytes=0-1"
        for attempt in range(self.retries + 1):
            self.limiter.wait()
            try:
                request = urllib.request.Request(url, headers=headers, method=method)
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return {
                        "status": response.status,
                        "headers": {key.lower(): value for key, value in response.headers.items()},
                        "first_bytes": response.read(2).hex() if method == "GET" else None,
                    }
            except urllib.error.HTTPError as error:
                result = {"status": error.code, "error": str(error)}
                error.close()
                retryable = error.code == 429 or 500 <= error.code <= 599
                if not retryable or attempt == self.retries:
                    return result
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                result = {"status": None, "error": str(error)}
                if attempt == self.retries:
                    return result
            time.sleep(self.retry_delay * (attempt + 1))
        raise AssertionError("unreachable")

    def probe(self, version: Version, architecture: str) -> dict:
        name = f"ShadowBot-{version}-{architecture}.exe"
        url = f"{self.base_url}/{name}"
        result = {"version": str(version), "architecture": architecture,
                  "url": url, "checked_at": utc_now()}
        head = self.request(url, "HEAD")
        result["head_status"] = head["status"]
        if head["status"] in (404, 410):
            return {**result, "status": "not_found"}
        if head["status"] not in (200, 206, 405, 501):
            return {**result, "status": "error", "error": head.get("error", "Unexpected HEAD response")}

        sample = self.request(url, "GET")
        result["range_status"] = sample["status"]
        if sample["status"] in (404, 410):
            return {**result, "status": "not_found"}
        if sample["status"] not in (200, 206):
            return {**result, "status": "error", "error": sample.get("error", "Unexpected GET response")}
        metadata = {**head.get("headers", {}), **sample.get("headers", {})}
        content_range = metadata.get("content-range", "")
        total = re.search(r"/(\d+)$", content_range)
        size_text = total.group(1) if total else head.get("headers", {}).get("content-length")
        result.update({
            "size_bytes": int(size_text) if size_text and size_text.isdigit() else None,
            "last_modified": metadata.get("last-modified"),
            "etag": metadata.get("etag"),
            "content_range": content_range or None,
            "first_bytes": sample["first_bytes"],
            "mz_header": sample["first_bytes"] == "4d5a",
        })
        if not result["mz_header"]:
            return {**result, "status": "invalid", "error": "Response does not start with the MZ executable header"}
        return {**result, "status": "available"}


