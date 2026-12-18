"""Schema-checked function calls over the existing Chat Completions transport."""

from dataclasses import dataclass
import re

from pydantic import BaseModel, ValidationError

from .serialization import dump


class ArgumentError(ValueError):
    """Retain a rejected draft only for in-memory field repair, outside the transcript."""

    def __init__(self, message, location, draft):
        super().__init__(message)
        self.location = location
        self.draft = draft


@dataclass(frozen=True)
class Function:
    name: str
    description: str
    arguments: type[BaseModel]

    def spec(self):
        return dict(name=self.name, description=self.description, parameters=self.arguments.model_json_schema())

    def validate(self, raw):
        try:
            value = self.arguments.model_validate_json(raw)
        except ValidationError as exc:
            # Do not copy data, SQL, a provider body or Pydantic help URLs into the error.
            error = exc.errors(include_url=False, include_input=False)[0]
            location = ".".join(map(str, error["loc"])) or "arguments"
            raise ArgumentError(f"{self.name}.{location}: {error['msg'][:180]}", error["loc"], raw) from None
        return value.model_dump(exclude_none=True, exclude_unset=True)


def sensitive(raw, key):
    return (bool(key and key in raw) or
            bool(re.search(r"(?i)\bsk-[a-z0-9_-]{16,}|\bauthorization\s*:", raw)))


class Dialogue:
    """A role owns its transcript. Only public arguments and a tool outcome return on repair."""

    def __init__(self, mode):
        if mode not in {"functions", "json"}:
            raise ValueError("SL_TOOL_MODE must be functions or json")
        self.mode = mode
        self.history = []
        self.pending = None

    def request(self, system, data, tool):
        # Copy at the boundary so an in-flight request and its receipt cannot be mutated.
        messages = list(self.history) or [{"role": "system", "content": system}]
        if self.pending:
            messages.append({"role": "tool", "tool_call_id": self.pending, "content": dump(data)})
        else:
            messages.append({"role": "user", "content": dump(data)})
        spec = tool.spec()
        if self.mode == "functions":
            return dict(messages=messages, tools=[dict(type="function", function=spec)],
                        tool_choice=dict(type="function", function=dict(name=tool.name)))
        messages.append(dict(role="user", content="Supply one JSON argument object for " + dump(spec)))
        return dict(messages=messages, response_format={"type": "json_object"})

    def accept(self, messages, choice, tool):
        if choice.get("finish_reason") not in {"stop", "tool_calls", None}:
            raise ValueError("Incomplete tool arguments: " + str(choice.get("finish_reason"))[:30])
        msg = choice.get("message") or {}
        if self.mode == "json":
            if msg.get("tool_calls") or not isinstance(msg.get("content"), str):
                raise ValueError("Expected one JSON response")
            raw = msg["content"]
            answer = dict(role="assistant", content=raw)
            call_id = None
        else:
            calls = msg.get("tool_calls")
            if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
                raise ValueError("Expected exactly one function call for " + tool.name)
            entry = calls[0]
            call_id = entry.get("id")
            func = entry.get("function") or {}
            if (entry.get("type") != "function" or not isinstance(call_id, str)
                    or not re.fullmatch(r"[\w.:-]{1,256}", call_id) or not isinstance(func, dict)
                    or func.get("name") != tool.name or not isinstance(func.get("arguments"), str)):
                raise ValueError("Invalid function identity or arguments for " + tool.name)
            raw = func["arguments"]
            call = dict(type="function", id=call_id, function=dict(name=tool.name, arguments=raw))
            answer = dict(role="assistant", content=None, tool_calls=[call])
        # A rejected call is never executed. Only well-formed messages enter the transcript.
        parsed = tool.validate(raw)
        self.history = [*messages, answer]
        self.pending = call_id
        return parsed, raw
