from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest

from scripts.probe import ProbeClient, Version, candidate_versions
from scripts.update import build_plan, merge_official_notes, merge_probe
from scripts.render import readme, version_rows, format_size, file_modified, file_time


def state():
    return {"bases": {"x64": "6.4.14", "x86": "6.4.14"}, "pending": {}}


def config():
    return {"initial_version": "6.4.14", "minor_lookahead": 1, "max_patch": 99,
            "metadata_refresh_hours": 24, "seed_versions": [], "backfill_ranges": [],
            "repository": "example/ShadowBot-version", "site_url": "https://example.github.io/ShadowBot-version/"}


def result(version="6.4.20", arch="x64", status="available"):
    return {"version": version, "architecture": arch, "status": status, "checked_at": "2026-12-10T00:00:00+00:00",
            "url": f"https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-{version}-{arch}.exe", "size_bytes": 1048576}


class DiscoveryTests(unittest.TestCase):
    def test_minimum_version_filters_official_notes_seeds_backfill_and_pending(self):
        cfg, saved, records = config(), state(), {}
        cfg.update({"minimum_version": "5.0.0", "seed_versions": ["4.99.99", "5.0.0"],
                    "backfill_ranges": [{"major": 4, "minor": 99, "start_patch": 98, "end_patch": 99}]})
        saved["pending"]["4.9.0/x86"] = {"version": "4.9.0", "architecture": "x86"}
        official = merge_official_notes(records, [{"clientVersion": "4.99.99"}, {"clientVersion": "5.0.0"}],
                                        "2026-12-10T00:00:00+00:00", Version.parse("5.0.0"))
        self.assertEqual(official, {"5.0.0"})
        plan = build_plan(cfg, saved, records, official, True, datetime(2026, 12, 10, tzinfo=timezone.utc))
        self.assertIn(Version.parse("5.0.0"), plan)
        self.assertTrue(all(version >= Version.parse("5.0.0") for version in plan))

    def test_range_descends_numerically_and_covers_minor_transition(self):
        versions = candidate_versions(Version.parse("6.4.14"), 1, 99)
        self.assertEqual(len(versions), 100)
        self.assertEqual((str(versions[0]), str(versions[-1])), ("6.5.14", "6.4.15"))
        self.assertEqual([str(v) for v in versions[14:17]], ["6.5.0", "6.4.99", "6.4.98"])
        self.assertEqual(versions, sorted(set(versions), reverse=True))

    def test_architectures_advance_independently_and_failed_older_pair_is_retried(self):
        records, saved = {}, state()
        self.assertTrue(merge_probe(records, saved, result("6.5.2", "x64")))
        merge_probe(records, saved, result("6.4.30", "x86"))
        merge_probe(records, saved, result("6.4.20", "x64", "error"))
        self.assertEqual(saved["bases"], {"x64": "6.5.2", "x86": "6.4.30"})
        plan = build_plan(config(), saved, records, set(), False, datetime(2026, 12, 10, tzinfo=timezone.utc))
        self.assertIn("x64", plan[Version.parse("6.6.2")])
        self.assertIn("x86", plan[Version.parse("6.5.30")])
        self.assertIn("x64", plan[Version.parse("6.4.20")])
        self.assertNotIn("changelog", records["6.5.2"])

    def test_discovery_does_not_invent_release_date_or_overwrite_availability_on_timeout(self):
        records, saved = {}, state()
        merge_probe(records, saved, result())
        merge_probe(records, saved, result(status="error"))
        self.assertEqual(records["6.4.20"]["assets"]["x64"]["status"], "available")
        self.assertNotIn("published_at", records["6.4.20"])
        self.assertIn("6.4.20/x64", saved["pending"])
        merge_probe(records, saved, result())
        self.assertNotIn("6.4.20/x64", saved["pending"])

    def test_official_notes_are_preserved_and_script_markup_removed(self):
        records = {}
        merge_official_notes(records, [{"clientVersion": "6.3.39", "clientType": "rpa-win", "publishDate": "2026-10-29",
                                     "description": "<p>功能更新</p><script>alert(1)</script><p>1. 优化流程</p>"}], "2026-12-10T00:00:00+00:00")
        self.assertEqual(records["6.3.39"]["published_at"], "2026-10-29")
        self.assertIn("优化流程", records["6.3.39"]["changelog"])
        self.assertNotIn("alert", records["6.3.39"]["changelog"])


class RendererTests(unittest.TestCase):
    def test_file_time_uses_newest_available_http_last_modified_in_china_timezone(self):
        record = {"version": "6.4.14", "published_at": "2026-12-08", "assets": {
            "x64": {"status": "available", "last_modified": "Thu, 19 Nov 2026 04:00:23 GMT", "url": "https://example.com/x64.exe"},
            "x86": {"status": "available", "last_modified": "Wed, 18 Nov 2026 23:44:18 GMT", "url": "https://example.com/x86.exe"},
            "other": {"status": "error", "last_modified": "Thu, 10 Dec 2026 04:00:23 GMT"}}}
        self.assertEqual(file_time(record), "2026-11-19 12:00")
        page = version_rows([record])
        self.assertIn('datetime="2026-11-19T12:00:23+08:00"', page)
        self.assertNotIn("2026-12-08", page)
        self.assertNotIn("官方发布日期", page)
        self.assertNotIn("首次收录", page)
        record["assets"]["x86"]["last_modified"] = "Thu, 19 Nov 2026 05:00:00 GMT"
        self.assertEqual(file_time(record), "2026-11-19 13:00")

    def test_missing_or_invalid_file_time_never_falls_back_to_discovery_or_publish_date(self):
        for value in (None, "invalid", "Wed, 18 Nov 2026 23:44:18", ""):
            record = {"version": "6.4.14", "published_at": "2026-12-08", "first_seen_at": "2026-12-10T00:00:00+00:00",
                      "assets": {"x64": {"status": "available", "url": "https://example.com/x64.exe", "last_modified": value}}}
            self.assertIsNone(file_modified(record))
            self.assertEqual(file_time(record), "时间未提供")
            self.assertNotIn("<time", version_rows([record]))

    def test_readme_only_shows_five_rows_and_website_keeps_all(self):
        records, saved = {}, state()
        for patch in range(20, 13, -1):
            merge_probe(records, saved, result(f"6.4.{patch}", "x64"))
        catalog = {"versions": list(records.values()), "checked_at": "2026-12-10T00:00:00+00:00", "bases": saved["bases"]}
        markdown = readme(catalog, config())
        self.assertEqual(markdown.count("| [6.4."), 5)
        self.assertIn("6.4.16", markdown)
        self.assertNotIn("[6.4.15]", markdown)
        self.assertIn("id=\"v6-4-14\"", version_rows(catalog["versions"]))
        self.assertIn("暂无公开更新说明", markdown)
        self.assertNotIn("历史补扫：", markdown)
        self.assertNotIn("## 自动检测方式", markdown)
        self.assertNotIn("## 本地运行", markdown)

    def test_notes_escape_html_and_downloads_are_direct(self):
        records, saved = {}, state()
        merge_probe(records, saved, result())
        records["6.4.20"]["changelog"] = "<img src=x onerror=alert(1)>"
        page = version_rows(list(records.values()))
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;img", page)
        self.assertIn("https://winrobot-pub-a-oss.winrobot360.com/client/install/ShadowBot-6.4.20-x64.exe", page)
        self.assertEqual(format_size(1048576), "1.0 MiB")


class FakeInstaller(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        if "6.4.16-" in self.path:
            self.send_error(404)
        elif "6.4.17-" in self.path:
            self.send_error(503)
        elif "6.4.18-" in self.path:
            self.send_error(405)
        else:
            self.send_response(200)
            self.send_header("Content-Length", "1000")
            self.end_headers()

    def do_GET(self):
        self.send_response(206)
        self.send_header("Content-Range", "bytes 0-1/1000")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"<h" if "6.4.19-" in self.path else b"MZ")


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeInstaller)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.client = ProbeClient(f"http://127.0.0.1:{cls.server.server_port}", requests_per_second=10000, retries=0)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_mz_header_and_total_size(self):
        response = self.client.probe(Version.parse("6.4.15"), "x64")
        self.assertEqual(response["status"], "available")
        self.assertEqual(response["size_bytes"], 1000)

    def test_404_and_server_error_are_separate(self):
        self.assertEqual(self.client.probe(Version.parse("6.4.16"), "x64")["status"], "not_found")
        self.assertEqual(self.client.probe(Version.parse("6.4.17"), "x64")["status"], "error")

    def test_head_fallback_and_invalid_response(self):
        self.assertEqual(self.client.probe(Version.parse("6.4.18"), "x86")["status"], "available")
        self.assertEqual(self.client.probe(Version.parse("6.4.19"), "x86")["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
