"""Test-only function-call fixtures. Production never imports this module."""

import json
from unittest.mock import Mock


def reply(content, payload, tokens=32):
    name = payload["tool_choice"]["function"]["name"]
    if name == "verify_render" and isinstance(content, str):
        request = json.loads(payload["messages"][1]["content"])
        expected = []
        for mark in request["objective"]["design"]["marks"]:
            table = mark["table"]
            fields = list(request["tables"][table][0])
            expected.append(dict(table=table, fields=fields, count=request["counts"][table]))
        content = dict(code=content, expected=expected)
    call = dict(id="fixture_" + str(len(payload["messages"])), type="function",
                function=dict(name=name, arguments=json.dumps(content)))
    return Mock(status_code=200, json=lambda: {
        "choices": [dict(finish_reason="tool_calls", message={"tool_calls":[call]})],
        "usage": {"total_tokens":tokens}})


def replies(steps, tokens=32):
    iterator = iter(steps)

    def answer(*args, **kwargs):
        return reply(next(iterator), kwargs["json"], tokens)

    return answer


def fake_browser(tables, code, *, design, **kwargs):
    bindings, encodings = [], []
    for mark in design["marks"]:
        table = mark["table"]
        size = len(tables[table])
        bindings.append(dict(table=table, total=size, covered=size, accounted=1, visible=size))
        for channel, field in mark.get("channels", {}).items():
            encodings.append(dict(table=table, channel=channel, field=field, ok=True))
    visible = sum(r["visible"] for r in bindings)
    view = dict(visible=visible, bindings=bindings, encodings=encodings, issues=[])
    return dict(visible=visible, clipped=0, design={"selected":design["selected"]},
                views=[dict(view, width=w, height=h) for w,h in [(900,560),(390,844),(1440,900)]])
