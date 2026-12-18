"""Optional Chat Completions SSE transport. Never replay a request."""

from dataclasses import dataclass
import json


@dataclass
class Completion:
    data: dict
    status_code: int = 200

    def json(self):
        return self.data


def collect(response, check):
    """Reconstruct one visible answer and its final usage, discarding private deltas."""
    if response.status_code != 200 or "event-stream" not in response.headers.get("Content-Type", "").lower():
        return response
    parts = []
    calls = {}
    info = {}
    finish = None
    size = 0
    with response:
        for line in response.iter_lines():
            check()
            size += len(line)
            if size > 8_000_000:
                raise ValueError("Stream exceeded response size limit")
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                if not finish:
                    raise ValueError("Incomplete streamed completion")
                message = {"content": "".join(parts)}
                if calls:
                    message["tool_calls"] = [calls[k] for k in sorted(calls)]
                return Completion({**info, "choices": [{"finish_reason": finish, "message": message}]})
            if not data:
                continue
            obj = json.loads(data)
            if obj.get("error"):
                raise ValueError("Upstream streaming error")
            for k in ("model", "id", "usage"):
                if obj.get(k) is not None:
                    info[k] = obj[k]
            for choice in obj.get("choices") or []:
                if choice.get("index", 0) != 0:
                    continue
                delta = choice.get("delta") or {}
                for fragment in delta.get("tool_calls") or []:
                    index = fragment.get("index", 0)
                    if type(index) is not int or not 0 <= index < 16:
                        raise ValueError("Invalid stream function index")
                    call = calls.setdefault(index, {"function": {"name": "", "arguments": ""}})
                    for key in ("id", "type"):
                        if fragment.get(key):
                            if key in call and call[key] != fragment[key]:
                                raise ValueError("Conflicting streamed function identity")
                            call[key] = fragment[key]
                    fn = fragment.get("function") or {}
                    for key in ("name", "arguments"):
                        if fn.get(key):
                            call["function"][key] += fn[key]
                content = delta.get("content")
                if isinstance(content, str):
                    parts.append(content)
                finish = choice.get("finish_reason") or finish
    raise ValueError("Incomplete stream without a terminal event")
