"""Self-update: versions, checksums and the "never loop" guard (no network)."""
import hashlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from perry import updater as u


def release(version, body, **over):
    a = {"name": u.ASSET, "digest": "sha256:" + hashlib.sha256(body).hexdigest(),
         "browser_download_url": u.DOWNLOADS + f"desktop-v{version}/{u.ASSET}", **over}
    return {"tag_name": f"desktop-v{version}", "assets": [a]}


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for name, val in (("folder", lambda: self.dir.name),
                          ("current_version", lambda: "1.0.9"),
                          ("enabled", lambda cfg: cfg.get("auto_update", True))):
            p = mock.patch.object(u, name, val)
            p.start()
            self.addCleanup(p.stop)

    def fetch(self, rel, body):
        with mock.patch.object(u.urllib.request, "urlopen",
                               side_effect=[io.BytesIO(json.dumps(rel).encode()), io.BytesIO(body)]):
            return u.check_and_download()

    def start(self, cfg=None):
        with mock.patch.object(u.subprocess, "Popen") as run, \
                mock.patch("ctypes.windll", mock.MagicMock(), create=True):
            return u.apply_pending(cfg or {}, hidden=True), run

    def test_versions_compare_as_numbers(self):
        self.assertTrue(u.newer("1.0.10", "1.0.9"))
        self.assertFalse(u.newer("1.0.9", "1.0.9"))
        self.assertFalse(u.newer("evil", "1.0.9"))

    def test_download_then_install_on_next_start(self):
        self.assertEqual(self.fetch(release("1.0.10", b"new"), b"new"), "1.0.10")
        done, run = self.start()
        self.assertTrue(done)
        self.assertIn("/REOPEN=hidden", run.call_args[0][0])

    def test_wrong_checksum_is_refused(self):
        with self.assertRaises(ValueError):
            self.fetch(release("1.0.10", b"new"), b"tampered")
        self.assertEqual(os.listdir(self.dir.name), [])

    def test_file_changed_after_download_is_not_run(self):
        self.fetch(release("1.0.10", b"new"), b"new")
        with open(os.path.join(self.dir.name, "PerrySetup-1.0.10.exe"), "wb") as f:
            f.write(b"swapped")
        done, run = self.start()
        self.assertFalse(done or run.called)

    def test_other_addresses_and_missing_checksums_are_ignored(self):
        self.assertIsNone(u.parse_release(release("1.0.10", b"x", browser_download_url="https://x.test/a.exe")))
        self.assertIsNone(u.parse_release(release("1.0.10", b"x", digest=None)))

    def test_same_version_downloads_nothing(self):
        self.assertIsNone(self.fetch(release("1.0.9", b"x"), b"x"))

    def test_a_failing_installer_cannot_loop(self):
        self.fetch(release("1.0.10", b"new"), b"new")
        self.assertEqual([self.start()[0] for _ in range(3)], [True, True, False])

    def test_finished_update_is_cleaned_up(self):
        self.fetch(release("1.0.10", b"new"), b"new")
        with mock.patch.object(u, "current_version", lambda: "1.0.10"):
            self.assertFalse(self.start()[0])
        self.assertEqual(os.listdir(self.dir.name), [])

    def test_can_be_turned_off(self):
        self.fetch(release("1.0.10", b"new"), b"new")
        self.assertFalse(self.start({"auto_update": False})[0])
