"""Check the actual preflight subprocess boundary without launching a browser."""

import os
from subprocess import CompletedProcess
import unittest
from unittest.mock import patch

from engine.agents import preflight


class BrowserEnvironmentTests(unittest.TestCase):
    def child(self, browser_env):
        source = {
            **browser_env, "PATH": os.defpath, "SL_BROWSER": "chromium",
            "DASHSCOPE_API_KEY": "unavailable", "OPENAI_API_KEY": "unavailable",
            "ANTHROPIC_AUTH_TOKEN": "unavailable", "SL_ENDPOINT": "unavailable",
            "NODE_OPTIONS": "--untrusted", "SL_TRACE": "unavailable",
        }
        completed = CompletedProcess(["node"], 0, stdout=b'{"marks":1}', stderr=b"")
        with patch.dict(os.environ, source, clear=True), patch("engine.agents.frame", return_value="<html>"), \
                patch("engine.agents.subprocess.run", return_value=completed) as invoked:
            self.assertEqual(preflight({}, ""), {"marks": 1})
        invoked.assert_called_once()
        self.assertEqual(invoked.call_args.args[0][-1], "scripts/preflight.mjs")
        return invoked.call_args.kwargs["env"]

    def test_home_and_browser_cache_are_preserved_without_provider_or_node_configuration(self):
        for settings in (
            {"HOME": "/home/reviewer"},
            {"HOME": "/Users/Research Lab"},
            {"HOME": "/home/reviewer", "XDG_CACHE_HOME": "/var/cache/reviewer"},
            {"HOME": "/home/reviewer", "PLAYWRIGHT_BROWSERS_PATH": "/opt/browser builds"},
            {"USERPROFILE": r"C:\Review User", "LOCALAPPDATA": r"C:\Review User\AppData\Local"},
        ):
            with self.subTest(names=list(settings)):
                target = self.child(settings)
                self.assertEqual(target, dict(PATH=os.defpath, SL_BROWSER="chromium", **settings))

    def test_absent_cache_settings_are_not_invented(self):
        self.assertEqual(self.child({}), {"PATH": os.defpath, "SL_BROWSER": "chromium"})
