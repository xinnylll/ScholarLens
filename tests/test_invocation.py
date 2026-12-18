import json
import os
import unittest
from unittest.mock import patch

import requests

from engine.agents import Run, Stopped
from engine.chat import collect
from engine.gates import Arguments
from engine.invocation import Dialogue, Function


class Describe(Arguments):
    result: str


TOOL = Function("describe", "Declare an observation", Describe)


def choice(name="describe", args='{"result":"ok"}'):
    return dict(finish_reason="tool_calls", message=dict(
        role="assistant", reasoning_content="not public",
        tool_calls=[dict(type="function", id="call_a", function=dict(name=name, arguments=args))]))


def stream(parts):
    r = requests.Response()
    r.status_code = 200
    r.headers["Content-Type"] = "text/event-stream"
    r._content = b"".join(b"data: " + json.dumps(p).encode() + b"\n\n" for p in parts) + b"data: [DONE]\n"
    r._content_consumed = True
    return r


class FunctionTests(unittest.TestCase):
    def test_fragmented_call_uses_one_request_and_one_tool_result_on_repair(self):
        first = dict(index=0, type="function", id="call_a", function={"name": "describe", "arguments": '{"res'})
        second = dict(index=0, function={"arguments": 'ult":"ok"}'})
        parts = [dict(choices=[dict(delta=dict(tool_calls=[first], reasoning_content="hidden"))]),
                 dict(choices=[dict(delta=dict(tool_calls=[second]), finish_reason="tool_calls")]),
                 dict(choices=[], usage={"total_tokens": 11})]
        with patch.dict(os.environ, {"SL_CHAT_TRANSPORT": "stream", "SL_TOOL_MODE": "functions"}), patch(
            "engine.agents.configuration", return_value=({"provider":"openai", "model":"mock"}, "secret-never-share", "https://invalid.example/v1")
        ), patch("engine.agents.requests.post", side_effect=[stream(parts), stream(parts)]) as http:
            job = Run("test")
            self.assertEqual(job.ask("Planner", "prefix", {"scope":"all"}, tool=TOOL), {"result":"ok"})
            job.ask("Planner", "prefix", {"fix":"Missing information"}, tool=TOOL)
        self.assertEqual((job.calls,job.tokens,http.call_count), (2,22,2))
        first, second = [c.kwargs["json"] for c in http.call_args_list]
        self.assertNotIn("response_format", first)
        self.assertEqual(first["tool_choice"]["function"]["name"], "describe")
        self.assertEqual(first["tools"][0]["function"]["parameters"]["required"], ["result"])
        self.assertEqual(second["messages"][:2], first["messages"])
        self.assertEqual(second["messages"][2]["role"], "assistant")
        self.assertEqual(second["messages"][3]["tool_call_id"], "call_a")
        self.assertEqual(second["messages"][3]["role"], "tool")
        self.assertNotIn("hidden", json.dumps(second))
        self.assertNotIn("secret-never-share", json.dumps(job.trace))

    def test_conflicting_id_stream_and_unexpected_dispatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            collect(stream([dict(choices=[dict(delta=dict(tool_calls=[{"id":i}]))]) for i in ["a","b"]]), lambda:None)
        dialog = Dialogue("functions")
        multiple = choice()
        multiple["message"]["tool_calls"] *= 2
        for invalid in (choice("outside"), choice(args='{"result":23}'), choice(args="{"),
                        choice(args='{"result":"ok","extra":1}'), multiple,
                        dict(choice(), finish_reason="length"), {"message":{"content":"skip"}}):
            with self.assertRaises(ValueError):
                dialog.accept([], invalid, TOOL)
        self.assertEqual(dialog.history, [])

    def test_json_only_provider_is_an_explicit_mode(self):
        dialog = Dialogue("json")
        packet = dialog.request("prefix", {"field":"x"}, TOOL)
        self.assertNotIn("tools", packet)
        self.assertEqual(packet["response_format"], {"type":"json_object"})
        decoded, _ = dialog.accept(packet["messages"], {"message":{"content":'{"result":"abc"}'}}, TOOL)
        self.assertEqual(decoded, {"result":"abc"})
        with self.assertRaises(ValueError):
            Dialogue("silent_retry")

    def test_billed_input_reserve_blocks_unaffordable_replay_before_sending(self):
        with patch("engine.agents.configuration", return_value=({"provider":"openai","model":"m"},
                                                              "local-only","https://invalid.example")), \
                patch.dict(os.environ, {"SL_TOOL_MODE":"functions"}):
            job = Run("test")
            with patch.object(job, "send") as send:
                send.return_value.status_code = 200
                send.return_value.json.return_value = dict(choices=[choice()],
                    usage=dict(total_tokens=24000,prompt_tokens=23000))
                job.ask("Analyst","prefix",{},tool=TOOL)
                with self.assertRaisesRegex(Stopped, "before retrying"):
                    job.ask("Analyst","prefix",{"error":"test"},tool=TOOL)
                self.assertEqual(job.calls,1)
                send.assert_called_once()

    def test_provider_switch_and_sensitive_response(self):
        with patch.dict(os.environ, {"SL_PROVIDER":"dashscope","DASHSCOPE_API_KEY":"unit-reserved",
                                    "SL_TOOL_MODE":"functions"}, clear=True):
            job = Run("test")
            self.assertTrue(job.endpoint.startswith("https://dashscope."))
            with patch.object(job,"send") as sender:
                sender.return_value.status_code = 200
                sender.return_value.json.return_value = dict(usage={"total_tokens":5},
                    choices=[choice(args='{"result":"unit-reserved"}')])
                with self.assertRaisesRegex(Stopped,"Sensitive") as exc:
                    job.ask("Analyst", "safe", {}, tool=TOOL)
                self.assertNotIn("unit-reserved", str(exc.exception))
                self.assertEqual(job.trace, [])
                self.assertFalse(sender.call_args.args[1]["enable_thinking"])
