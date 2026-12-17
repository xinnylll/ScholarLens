"""Protocol guard tests. No network or model access."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests

from engine.agents import Stopped
from scripts.intent_live import LIMIT, Meter, MeteredRun, read, revision


class StudyMeterTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.meter = Meter(self.home)
        self.enterContext(patch.dict(os.environ, dict(OPENAI_API_KEY="private-placeholder",
            SL_PROVIDER="openai", SL_ENDPOINT="https://gateway.example/v1", SL_MODEL="listed-model")))

    def test_version_check_drops_partial_git_config_and_credentials(self):
        with patch.dict(os.environ, {"GIT_CONFIG_COUNT": "3", "GIT_CONFIG_VALUE_1": "private-placeholder"}):
            with patch("scripts.intent_live.subprocess.check_output", return_value="abc123\n") as git:
                self.assertEqual(revision(), "abc123")
                env = git.call_args.kwargs["env"]
                self.assertFalse(any(k.startswith("GIT_CONFIG_") for k in env))
                self.assertNotIn("OPENAI_API_KEY", env)

    def test_attempts_do_not_reset_when_the_command_restarts(self):
        for i in range(3):
            n, _ = Meter(self.home).begin(1)
            self.assertEqual(n, i+1)
        with self.assertRaisesRegex(Stopped, "attempt limit"):
            Meter(self.home).begin(1)
        with self.assertRaisesRegex(Stopped, "Audit"):
            self.meter.begin(2)

    def test_transport_failure_is_charged_and_never_logged_raw(self):
        job = MeteredRun(self.meter, 1, 1, None, {})
        def fail(*args, **kwargs):
            self.assertEqual(self.meter.count(), 1)
            self.assertFalse(kwargs["allow_redirects"])
            raise requests.Timeout("private-placeholder")
        with patch("engine.agents.requests.post", side_effect=fail):
            with self.assertRaisesRegex(Stopped, "Timeout"):
                job.ask("Planner", "test", {})
        path = self.meter.receipts / "01.json"
        self.assertEqual(read(path)["status"], "failed")
        self.assertNotIn("private-placeholder", path.read_text("utf8"))

    def test_thirty_first_reservation_never_reaches_the_transport(self):
        for i in range(LIMIT):
            Meter(self.home).reserve(dict(turn=i//10+1))
        job = MeteredRun(self.meter, 3, 1, None, {})
        with patch("engine.agents.requests.post") as transport:
            with self.assertRaisesRegex(Stopped, "Study budget"):
                job.ask("Planner", "test", {})
            transport.assert_not_called()

    def test_response_receipt_has_only_public_metadata(self):
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(dict(id="provider-private-id", model="reported-model",
            choices=[dict(message=dict(content='{"value": 4}', reasoning_content="undisclosed"))],
            usage=dict(total_tokens=13, completion_tokens=7, prompt_tokens=6, vendor_detail="private-placeholder")
        )).encode()
        job = MeteredRun(self.meter, 1, 1, None, {})
        with patch("engine.agents.requests.post", return_value=response):
            self.assertEqual(job.ask("Planner", "test", {}), {"value": 4})
        path = self.meter.receipts / "01.json"
        row = read(path)
        self.assertEqual(row["returned_model"], "reported-model")
        self.assertEqual(row["usage"]["total_tokens"], 13)
        self.assertIsNone(row["cost_usd"])
        for phrase in ("private-placeholder", "provider-private-id", "undisclosed", "Authorization"):
            self.assertNotIn(phrase, path.read_text("utf8"))
