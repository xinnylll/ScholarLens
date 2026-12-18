"""Protocol guard tests. No network or model access."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests

from engine.agents import Stopped
from scripts.intent_live import LIMIT, Meter, MeteredRun, context_for, read, revision, write


class StudyMeterTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.meter = Meter(self.home)
        self.enterContext(patch.dict(os.environ, dict(OPENAI_API_KEY="private-placeholder",
            SL_PROVIDER="openai", SL_ENDPOINT="https://gateway.example/v1", SL_MODEL="listed-model")))

    def test_independent_question_has_no_context_and_shares_a_budget(self):
        self.assertEqual(context_for(self.home, 4), (None, {}))
        number, _ = self.meter.begin(4)
        self.assertEqual(number, 1)
        job = MeteredRun(self.meter, 4, number, None, {})
        self.assertIsNone(job.parent)
        self.assertFalse(job.focus or job.previous or job.selection)
        self.assertIn("被引次数", job.question)
        with self.assertRaisesRegex(Stopped, "Independent"):
            MeteredRun(self.meter, 4, number, {"tables": {}}, {})
        with self.assertRaisesRegex(Stopped, "previous"):
            context_for(self.home, 3)
        with self.assertRaisesRegex(Stopped, "Invalid"):
            self.meter.begin(5)
        for _ in range(LIMIT):
            self.meter.reserve({"turn": 4})
        with self.assertRaisesRegex(Stopped, "budget"):
            self.meter.begin(1)

    def test_new_ledger_keeps_only_the_verified_first_selection(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from scripts.fork_intent import start

        source = Path("docs/agent-runs/v3-20261218")
        target = self.home / "followup"
        with redirect_stdout(StringIO()):
            start(source, target)
            with self.assertRaises(FileExistsError):
                start(source, target)
        self.assertEqual({p.name for p in target.iterdir()}, {"q1.json", "q1.audit.json", "inherited.json"})
        for name in ("q1.json", "q1.audit.json"):
            self.assertTrue((target / name).read_bytes() == (source / name).read_bytes())
        parent, selected = context_for(target, 2)
        self.assertEqual(parent["id"], read(source / "q1.json")["id"])
        self.assertEqual(selected, read(source / "q1.audit.json")["selection"])
        self.assertEqual(Meter(target).count(), 0)
        with self.assertRaisesRegex(Stopped, "Already accepted"):
            Meter(target).begin(1)
        proof = target / "q1.audit.json"
        write(proof, dict(read(proof), selection={"annual": [1]}))
        with self.assertRaisesRegex(Stopped, "Inherited selection changed"):
            context_for(target, 2)
        with (target / "q1.json").open("ab") as f:
            f.write(b" ")
        with self.assertRaisesRegex(Stopped, "Previous result"):
            context_for(target, 2)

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

    def test_stream_collects_one_visible_answer_and_usage_without_replay(self):
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "text/event-stream; charset=utf-8"
        parts = [
            dict(id="stream-id", model="reported", choices=[dict(delta=dict(reasoning_content="private"))]),
            dict(choices=[dict(delta=dict(content='{"answer":'))]),
            dict(choices=[dict(delta=dict(content='42}'), finish_reason="stop")]),
            dict(usage=dict(total_tokens=7), choices=[]),
        ]
        response._content = ("\n\n".join("data: " + json.dumps(p) for p in parts) + "\n\ndata: [DONE]\n").encode()
        response._content_consumed = True
        job = MeteredRun(self.meter, 1, 1, None, {})
        with patch.dict(os.environ, {"SL_CHAT_TRANSPORT":"stream"}), \
                patch("engine.agents.requests.post", return_value=response) as send:
            self.assertEqual(job.ask("Planner", "test", {}), {"answer":42})
            send.assert_called_once()
            self.assertTrue(send.call_args.kwargs["stream"])
            self.assertTrue(send.call_args.kwargs["json"]["stream_options"]["include_usage"])
        receipt = read(self.meter.receipts / "01.json")
        self.assertEqual((receipt["transport"], receipt["usage"]["total_tokens"]), ("stream", 7))
        self.assertNotIn("private", json.dumps(receipt))

    def test_interrupted_stream_is_counted_and_not_replayed(self):
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Type"] = "text/event-stream"
        response._content = b'data: {"choices":[{"delta":{"content":"{}"}}]}\n'
        response._content_consumed = True
        job = MeteredRun(self.meter, 1, 1, None, {})
        with patch.dict(os.environ, {"SL_CHAT_TRANSPORT":"stream"}), \
                patch("engine.agents.requests.post", return_value=response) as send:
            with self.assertRaisesRegex(Stopped, "incomplete"):
                job.ask("Planner", "test", {})
            send.assert_called_once()
        self.assertEqual(self.meter.count(), 1)

    def test_failed_request_records_a_category_without_a_body(self):
        response = requests.Response()
        response.status_code = 500
        response._content = b'{"error":{"message":"private-placeholder upstream timeout"}}'
        response._content_consumed = True
        job = MeteredRun(self.meter, 1, 1, None, {})
        with patch("engine.agents.requests.post", return_value=response) as send:
            with self.assertRaisesRegex(Stopped, "HTTP 500"):
                job.ask("Planner", "test", {})
            send.assert_called_once()
        receipt = read(self.meter.receipts / "01.json")
        self.assertEqual(receipt["error_class"], "timeout")
        self.assertNotIn("private-placeholder", json.dumps(receipt))

    def test_explicit_continuation_shares_receipts_and_expires_after_one_attempt(self):
        for _ in range(3):
            self.meter.begin(1)
        for _ in range(LIMIT):
            self.meter.reserve({"turn": 1})
        new = Meter(self.home, continuation=True)
        with self.assertRaisesRegex(Stopped, "Start a continuation"):
            new.reserve({})
        number, _ = new.begin(1)
        self.assertEqual(number, 4)
        receipt = read(new.reserve(dict(turn=1, attempt=number)))
        self.assertTrue(receipt["continuation"])
        self.assertEqual(receipt["ordinal"], LIMIT+1)
        self.assertEqual(self.meter.count(), LIMIT+1)
        with self.assertRaisesRegex(Stopped, "one attempt"):
            new.begin(1)
        with self.assertRaisesRegex(Stopped, "budget"):
            Meter(self.home).begin(1)
        with self.assertRaisesRegex(Stopped, "budget"):
            Meter(self.home).reserve({})

    def test_function_arguments_link_to_receipt_without_private_stream_data(self):
        from engine.actions import PLAN
        from scripts.intent_live import digest
        from tests.tool_replies import reply
        number, _ = self.meter.begin(1)
        job = MeteredRun(self.meter, 1, number, None, {})
        def provider(*args, **kwargs):
            doc = reply({"mode":"clarify","scope":"Which collection?"}, kwargs["json"]).json()
            doc["choices"][0]["message"]["reasoning_content"] = "discard-this"
            from engine.chat import Completion
            return Completion(doc)
        with patch.dict(os.environ, {"SL_TOOL_MODE":"functions"}), patch("engine.agents.requests.post", side_effect=provider):
            job.ask("Planner", "prompt", {}, tool=PLAN)
        obs = job.outputs[0]
        recorded = read(self.meter.receipts / "01.json")
        self.assertEqual(recorded["content_sha256"], digest(obs["arguments"].strip()))
        self.assertEqual(recorded["function"], "declare_plan")
        self.assertNotIn("discard-this", json.dumps([recorded, obs, job.trace]))
        self.assertNotIn("private-placeholder", json.dumps([recorded, obs, job.trace]))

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
