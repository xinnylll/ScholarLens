"""Local SSE fixture with a real snapshot, SQL, renderer and a paused, mocked provider."""

import os
from threading import Event
from unittest.mock import patch

from engine import server
from engine.data import STATE
from tests.tool_replies import reply
from tests.worker.fixture import PLAN, QUERY, CODE

resume = Event()
CODE = CODE.replace("d.n*5", "d.n/40")
FLOW = iter([
    PLAN, QUERY, CODE, dict(decision="suggest", caption="Review the annual counts.", note="Review label spacing"),
    dict(PLAN, mode="reuse", edit_previous=True, title="Edited annual counts"),
    dict(edits=[dict(find="#08776b", replace="#1b476f")]), dict(decision="pass", caption="The same years.", note="Same population"),
])


def simulated_post(*args, **kwargs):
    if kwargs["json"]["tool_choice"]["function"]["name"] == "verify_render":
        if not resume.wait(22):
            raise AssertionError("Client did not receive the query sample in time")
    return reply(next(FLOW), kwargs["json"])


class TestHandler(server.Handler):
    def do_GET(self):
        if self.path == "/test-resume":
            resume.set()
            return self.respond({})
        return super().do_GET()


configuration = (dict(provider="mock", model="mock-sse", live=True), "fixture-private-sse", "https://invalid.example")
if __name__ == "__main__":
    server.STORE = STATE / ("browser-stream-" + str(os.getpid()) + ".sqlite")
    with patch.object(server, "Handler", TestHandler), patch.object(server, "configuration", return_value=configuration), \
            patch("engine.agents.configuration", return_value=configuration), \
            patch("engine.agents.requests.post", side_effect=simulated_post):
        server.main()
