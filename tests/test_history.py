import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts.history import historical_versions, merge_history, scan_major
from scripts.probe import Version, atomic_json


class FakeProbe:
    def __init__(self):
        self.calls = []
        self.fail = True

    def probe(self, version, arch):
        self.calls.append((str(version), arch))
        status = "not_found"
        if str(version) == "2.0.1" and arch == "x64":
            status = "available"
        if str(version) == "1.0.0" and arch == "x86" and self.fail:
            status = "error"
        return {"version": str(version), "architecture": arch, "status": status,
                "url": f"https://example.test/ShadowBot-{version}-{arch}.exe",
                "checked_at": "2026-12-10T00:00:00+00:00", "size_bytes": 1000}


class HistoryTests(unittest.TestCase):
    def test_full_bounds_are_numeric_descending_and_do_not_skip_patch_zero(self):
        settings = {"start_major": 1, "max_minor": 99, "max_patch": 99}
        upper = Version.parse("6.4.14")
        self.assertEqual(len(historical_versions(5, upper, settings)), 10000)
        self.assertEqual(len(historical_versions(6, upper, settings)), 415)
        versions = historical_versions(6, upper, settings)
        self.assertEqual((str(versions[0]), str(versions[-1])), ("6.4.14", "6.0.0"))
        self.assertIn(Version.parse("6.3.99"), versions)
        self.assertEqual(historical_versions(7, upper, settings), [])

    def test_checkpoint_resume_retries_only_unresolved_and_merge_preserves_newer_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cfg = {"repository": "example/catalog", "site_url": "https://example.test/", "initial_version": "2.0.1",
                   "download_base_url": "https://example.test", "history_scan": {"start_major": 1,
                   "max_minor": 1, "max_patch": 1, "workers_per_shard": 2, "checkpoint_links": 2}}
            state = {"bases": {"x64": "2.0.1", "x86": "2.0.1"}, "pending": {}}
            atomic_json(root / "config.json", cfg)
            atomic_json(root / ".state/probe.json", state)
            (root / "site").mkdir()
            (root / "site/template.html").write_text("{{VERSION_ROWS}}", encoding="utf-8")
            atomic_json(root / "data/versions.json", {"versions": []})
            client = FakeProbe()
            with contextlib.redirect_stdout(io.StringIO()):
                first = scan_major(root, 1, client=client)
                self.assertFalse(first["complete"])
                client.calls.clear()
                client.fail = False
                resumed = scan_major(root, 1, client=client)
                self.assertEqual(client.calls, [("1.0.0", "x86")])
                self.assertTrue(resumed["complete"])
                partial = merge_history(root, root / ".state/history")
                self.assertFalse(partial["history_scan"]["complete"])
                self.assertEqual(partial["history_scan"]["checked_links"], 8)
                self.assertEqual(partial["history_scan"]["installer_links"], 12)
                self.assertEqual(partial["history_scan"]["remaining_links"], 4)
                second = scan_major(root, 2, client=client)
                self.assertEqual(second["counts"], {"available": 1, "not_found": 3, "error": 0})
                merged = merge_history(root, root / ".state/history")
                self.assertTrue(merged["history_scan"]["complete"])
                self.assertEqual(merged["history_scan"]["installer_links"], 12)
                self.assertEqual(merged["versions"][0]["version"], "2.0.1")
                newer = deepcopy(merged)
                newer["versions"][0]["assets"]["x64"]["checked_at"] = "2026-12-11T00:00:00+00:00"
                newer["versions"][0]["assets"]["x64"]["size_bytes"] = 2000
                atomic_json(root / "data/versions.json", newer)
                merged = merge_history(root, root / ".state/history")
                self.assertEqual(merged["versions"][0]["assets"]["x64"]["size_bytes"], 2000)
                # Shrinking the supported range must exclude old catalog entries and
                # checkpoints even if an older workflow artifact contains them.
                cfg["minimum_version"] = "2.0.0"
                cfg["history_scan"]["start_major"] = 2
                atomic_json(root / "config.json", cfg)
                merged["versions"].append({"version": "1.0.0", "assets": {}})
                atomic_json(root / "data/versions.json", merged)
                saved_state = json.loads((root / ".state/probe.json").read_text(encoding="utf-8"))
                saved_state["pending"]["1.0.0/x86"] = {"version": "1.0.0", "architecture": "x86"}
                atomic_json(root / ".state/probe.json", saved_state)
                filtered = merge_history(root, root / ".state/history")
                self.assertEqual([row["version"] for row in filtered["versions"]], ["2.0.1"])
                self.assertEqual(filtered["history_scan"]["lower_bound"], "2.0.0")
                self.assertEqual(filtered["history_scan"]["installer_links"], 4)
                self.assertEqual(filtered["history_scan"]["checked_links"], 4)
                self.assertTrue(filtered["history_scan"]["complete"])
                self.assertEqual(json.loads((root / ".state/probe.json").read_text(encoding="utf-8"))["pending"], {})
                with self.assertRaises(ValueError):
                    scan_major(root, 1, client=client)
