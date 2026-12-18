import json
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256

from engine.agents import Run
from tests.function_audit import verify_functions
from tests.test_workflow import ANNUAL, ANALYSIS, CODE, PATCH, REVIEW
from tests.tool_replies import replies, fake_browser


class FunctionEvidenceTests(TestCase):
    def test_only_original_arguments_and_derived_code_are_accepted(self):
        calls, responses = [], []
        mock = replies([ANNUAL, ANALYSIS, CODE, PATCH, REVIEW])

        def post(*args, **kwargs):
            result = mock(*args, **kwargs)
            fn = result.json()["choices"][0]["message"]["tool_calls"][0]["function"]
            raw = fn["arguments"]
            ident = dict(function=fn["name"], ordinal=len(calls)+1, role=fn["name"])
            calls.append(dict(**ident, content_sha256=sha256(raw.encode()).hexdigest()))
            responses.append(dict(**ident, arguments=raw))
            return result

        with patch("engine.agents.configuration", return_value=(dict(provider="mock",model="fixture"),
                                                                "function-test", "https://invalid.example")), \
                patch("engine.agents.requests.post", side_effect=post), \
                patch("engine.agents.preflight", side_effect=[RuntimeError("Bad binding on line 1"),
                      fake_browser({"counts":[{}]*6}, CODE, design=ANNUAL["design"])]):
            result = Run("Annual estimates").run()
        verify_functions(result, calls, responses)
        for changed in [dict(code=result["code"]+" "), dict(repairs=4), dict(caption="Edited")]:
            with self.assertRaises(ValueError):
                verify_functions(dict(result, **changed), calls, responses)
        responses[3]["arguments"] = json.dumps(dict(edits=[]))
        with self.assertRaisesRegex(ValueError, "argument checksum"):
            verify_functions(result, calls, responses)
