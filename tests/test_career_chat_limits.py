from app.schemas.career_chat import CareerChatRequest
from app.services.career import MAX_HISTORY_CHARS, _trim_history


def test_long_assistant_reply_in_history_is_accepted():
    req = CareerChatRequest(
        message="next?",
        history=[{"role": "assistant", "content": "x" * 9000}] * 3,
    )
    assert len(req.history) == 3


def test_long_user_message_up_to_8k():
    assert CareerChatRequest(message="y" * 8000)
    import pytest
    with pytest.raises(Exception):
        CareerChatRequest(message="y" * 8001)


def test_trim_keeps_newest_within_budget():
    class M:
        def __init__(self, r, c): self.role, self.content = r, c
    hist = [M("user", f"{i}" * 10000) for i in range(5)]
    out = _trim_history(hist)
    assert sum(len(m["content"]) for m in out) <= MAX_HISTORY_CHARS
    assert out[-1]["content"].startswith("4")  # newest survives
    assert not any(m["content"].startswith("0") for m in out)


def test_chat_uses_low_reasoning_and_falls_back(monkeypatch):
    import json, httpx
    from types import SimpleNamespace
    from groq import BadRequestError
    from app.services import career

    calls = []

    def create(**kw):
        calls.append(kw)
        if "extra_body" in kw:
            req = httpx.Request("POST", "http://x")
            raise BadRequestError("nope", response=httpx.Response(400, request=req), body=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=" hi "))])

    monkeypatch.setattr(career, "client", SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    out = career.chat_with_career_coach(None, None, "hello", [])
    assert out == "hi"
    assert calls[0]["extra_body"] == {"reasoning_effort": "low"}
    assert "extra_body" not in calls[1] and calls[1]["max_tokens"] == career.CHAT_MAX_TOKENS


def test_413_becomes_friendly_error(monkeypatch):
    import httpx
    from types import SimpleNamespace
    from groq import APIStatusError
    from app.core.exceptions import LLMRateLimitError
    from app.services import career

    def create(**kw):
        req = httpx.Request("POST", "http://x")
        raise APIStatusError("too big", response=httpx.Response(413, request=req), body=None)

    monkeypatch.setattr(career, "client", SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    import pytest
    with pytest.raises(LLMRateLimitError):
        career.chat_with_career_coach(None, None, "hello", [])


def test_total_input_stays_under_budget(monkeypatch):
    from types import SimpleNamespace
    from app.services import career

    seen = {}

    def create(**kw):
        seen["chars"] = sum(len(m["content"]) for m in kw["messages"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])

    class M:
        def __init__(self, r, c): self.role, self.content = r, c

    monkeypatch.setattr(career, "client", SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    hist = [M("assistant", "h" * 9000) for _ in range(20)]
    career.chat_with_career_coach(None, None, "m" * 8000, hist)
    assert seen["chars"] <= career.MAX_INPUT_CHARS + 600
