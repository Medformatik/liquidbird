"""Shared offline Thunderbird fixture for rendered-style tests."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
THUNDERBIRD = Path("/Applications/Thunderbird Beta.app/Contents/MacOS/thunderbird")
SPEC = importlib.util.spec_from_file_location("liquidbird_demo", ROOT / "scripts/demo.py")
assert SPEC and SPEC.loader
demo = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = demo
SPEC.loader.exec_module(demo)


@unittest.skipUnless(
    os.environ.get("LIQUIDBIRD_UI_TESTS") == "1"
    and sys.platform == "darwin"
    and THUNDERBIRD.is_file(),
    "set LIQUIDBIRD_UI_TESTS=1 on macOS with Thunderbird Beta installed",
)
class ThunderbirdTestCase(unittest.TestCase):
    """Exercise LiquidBird against Thunderbird's generated XUL controls."""

    profile: Path
    process: subprocess.Popen[bytes]
    client: demo.MarionetteClient

    @classmethod
    def setUpClass(cls) -> None:
        demo.DEMO_ROOT.mkdir(exist_ok=True)
        workspace = tempfile.TemporaryDirectory(dir=demo.DEMO_ROOT, prefix=cls.__name__)
        cls.addClassCleanup(workspace.cleanup)
        cls.profile = Path(workspace.name) / "profile"
        demo.prepare(cls.profile, date(2026, 7, 28))
        # The global search widget is absent when indexing is disabled.
        with (cls.profile / "user.js").open("a", encoding="utf-8") as prefs:
            prefs.write('user_pref("mailnews.database.global.indexer.enabled", true);\n')
        port = demo.reserve_loopback_port()
        cls.process = demo.start_automated_thunderbird(
            THUNDERBIRD, cls.profile, "mail", port
        )
        cls.addClassCleanup(demo.terminate_demo, cls.process)
        cls.client = demo.MarionetteClient(port, 40)
        cls.addClassCleanup(cls.client.close)
        cls.client.command("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {}}})
        cls.client.command("Marionette:SetContext", {"value": "chrome"})

    def execute(self, script: str, *args: object) -> object:
        return self.client.command(
            "WebDriver:ExecuteScript",
            {
                "script": script,
                "args": list(args),
                "sandbox": "system",
                "newSandbox": True,
            },
        )

    def wait_for(self, script: str, *args: object) -> object:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            result = self.execute(script, *args)
            if result is not None:
                return result
            time.sleep(0.1)
        self.fail(f"Thunderbird did not render the requested controls: {args}")
