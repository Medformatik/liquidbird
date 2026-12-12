"""Structural tests for the synthetic Thunderbird screenshot fixture."""

from __future__ import annotations

import importlib.util
import json
import mailbox
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("liquidbird_demo", ROOT / "scripts/demo.py")
assert SPEC and SPEC.loader
demo = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = demo
SPEC.loader.exec_module(demo)


class DemoProfileTest(unittest.TestCase):
    profile = ROOT / ".demo" / "test-profile"

    @classmethod
    def setUpClass(cls) -> None:
        demo.prepare(cls.profile, date(2026, 7, 28))

    @classmethod
    def tearDownClass(cls) -> None:
        marker = cls.profile / demo.PROFILE_MARKER
        if marker.is_file():
            shutil.rmtree(cls.profile)

    def test_summary_and_native_fixture_counts(self) -> None:
        summary = json.loads((self.profile / "DEMO.json").read_text(encoding="utf-8"))
        self.assertTrue(summary["synthetic"])
        self.assertTrue(summary["offline"])
        self.assertTrue(summary["systemContactsDisabled"])
        self.assertEqual(16, sum(summary["mailboxes"].values()))
        self.assertEqual(7, summary["contacts"])
        self.assertEqual(6, summary["calendarEvents"])

        inbox = mailbox.mbox(self.profile / "Mail/studio.example.invalid/Inbox")
        try:
            self.assertEqual(10, len(inbox))
            self.assertEqual("Final review: Liquid launch assets", inbox[0]["Subject"])
            self.assertEqual(
                "Noah Williams <noah.williams@example.com>",
                inbox[0]["Cc"],
            )
        finally:
            inbox.close()

        database = sqlite3.connect(self.profile / "abook.sqlite")
        try:
            cards = database.execute(
                "SELECT COUNT(DISTINCT card) FROM properties WHERE name = '_vCard'"
            ).fetchone()[0]
            version = database.execute("PRAGMA user_version").fetchone()[0]
        finally:
            database.close()
        self.assertEqual(7, cards)
        self.assertEqual(4, version)

        calendar = (self.profile / "liquidbird-demo.ics").read_text(encoding="utf-8")
        self.assertEqual(6, calendar.count("BEGIN:VEVENT"))
        self.assertEqual(3, calendar.count("BEGIN:VTODO"))
        self.assertEqual(summary["tasks"], calendar.count("END:VTODO"))
        self.assertIn("DTSTART;VALUE=DATE:20260729", calendar)

    def test_privacy_and_offline_guards(self) -> None:
        prefs = (self.profile / "user.js").read_text(encoding="utf-8")
        self.assertIn('user_pref("offline.startup_state", 3);', prefs)
        self.assertIn('user_pref("network.online", false);', prefs)
        self.assertIn('user_pref("mail.rights.version", 1);', prefs)
        self.assertIn(
            'user_pref("mailnews.start_page_override.mstone", "999999.0");',
            prefs,
        )
        self.assertIn('user_pref("mailnews.start_page.override_url", "");', prefs)
        self.assertIn('user_pref("ldap_2.servers.osx.dirType", -1);', prefs)
        self.assertIn("studio.example.invalid", prefs)
        self.assertNotIn("@gmail.", prefs)
        self.assertNotIn("@icloud.", prefs)

        for path in (self.profile / "Mail").rglob("*"):
            if path.is_file():
                contents = path.read_bytes()
                self.assertNotIn(b"@gmail.", contents)
                self.assertNotIn(b"@icloud.", contents)

    def test_demo_shows_global_search(self) -> None:
        prefs = (self.profile / "user.js").read_text(encoding="utf-8")
        self.assertIn('user_pref("mailnews.database.global.indexer.enabled", true);', prefs)

    def test_theme_is_installed_from_working_tree(self) -> None:
        chrome = self.profile / "chrome"
        for name in (
            "liquidbird.css",
            "liquidbird-content.css",
            "custom.css",
            "userChrome.css",
            "userContent.css",
        ):
            self.assertEqual((ROOT / name).read_bytes(), (chrome / name).read_bytes())
        self.assertEqual(
            {path.name for path in (ROOT / "Icons").glob("*.svg")},
            {path.name for path in (chrome / "Icons").glob("*.svg")},
        )

    def test_release_demo_prepares_a_clean_profile_from_the_zip(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            release = Path(output)
            subprocess.run(
                [sys.executable, ROOT / "scripts/package_release.py", "--output", release],
                check=True, stdout=subprocess.DEVNULL,
            )
            with zipfile.ZipFile(next(release.glob("LiquidBird-*.zip"))) as archive:
                self.assertNotIn("chrome/custom.css", archive.namelist())
                archive.extractall(release)
            subprocess.run(
                [sys.executable, "scripts/demo.py", "prepare"], cwd=release,
                check=True, stdout=subprocess.DEVNULL,
            )
            chrome = release / ".demo/profile/chrome"
            for name in ("liquidbird.css", "liquidbird-content.css", "userChrome.css",
                         "userContent.css", "custom.css", "Icons/inbox.svg"):
                self.assertEqual((ROOT / name).read_bytes(), (chrome / name).read_bytes())

    def test_mail_capture_enables_local_system_automation(self) -> None:
        with patch.object(demo.subprocess, "Popen") as launch:
            demo.start_automated_thunderbird(demo.DEFAULT_THUNDERBIRD, self.profile, "mail", 2831)
        command = launch.call_args.args[0]
        env = launch.call_args.kwargs["env"]
        self.assertEqual("1", env["MOZ_REMOTE_ALLOW_SYSTEM_ACCESS"])
        self.assertEqual(
            {"marionette.port": 2831},
            json.loads(env["MOZ_MARIONETTE_PREF_STATE_ACROSS_RESTARTS"]),
        )
        self.assertIn("--marionette", command)
        self.assertIn("--remote-allow-system-access", command)
        self.assertIn("--no-remote", command)

    def test_automation_refuses_an_unmarked_profile(self) -> None:
        with patch.object(demo.subprocess, "Popen") as launch:
            with self.assertRaises(SystemExit):
                demo.start_automated_thunderbird(demo.DEFAULT_THUNDERBIRD, ROOT, "mail", 2828)
        launch.assert_not_called()

    def test_reset_refuses_unmarked_directory(self) -> None:
        unmarked = ROOT / ".demo" / "unmarked-test"
        unmarked.mkdir(parents=True, exist_ok=True)
        try:
            with self.assertRaises(SystemExit):
                demo.reset_generated_directory(unmarked)
        finally:
            unmarked.rmdir()


if __name__ == "__main__":
    unittest.main()
