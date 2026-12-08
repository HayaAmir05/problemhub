"""AI_MODE=groq: Groq client wrapper with a mocked SDK (no network, no key). CI stays on mock."""

import json
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.services import ai_analysis
from app.services.ai_analysis import (
    NO_WEB_SEARCH_NOTE,
    SYSTEM_PROMPT,
    AIAnalysisError,
    GroqAnalysisAI,
    MockAnalysisAI,
)
from tests.test_ai_analysis import GOOD

# --------------------------------------------------------------------------- fake SDK


def _resp(text: str, *, finish: str = "stop") -> Any:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
        model="openai/gpt-oss-120b",
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50),
    )


class FakeCompletions:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _client(*responses: Any) -> tuple[GroqAnalysisAI, FakeCompletions]:
    completions = FakeCompletions(list(responses))
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return GroqAnalysisAI(client=client), completions


_REQUEST = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")


def _status_error(cls: type[groq.APIStatusError], code: int) -> groq.APIStatusError:
    return cls("error", response=httpx.Response(code, request=_REQUEST), body=None)


# --------------------------------------------------------------------------- client wrapper


def test_valid_json_and_request_parameters() -> None:
    ai, calls = _client(_resp(json.dumps(GOOD)))
    outcome = ai.analyze("Clinic queue", "Patients wait for hours", "Healthcare and Wellbeing")

    r = outcome.result
    assert r.complexity == "easy" and len(r.suggested_tech) == 4
    # No web search: every link is dropped, even real-looking ones (no invented URLs).
    assert r.existing_solutions == [] and r.resources == []
    assert outcome.model == "openai/gpt-oss-120b"

    call = calls.calls[0]
    assert call["model"] == settings.groq_model
    assert [m["role"] for m in call["messages"]] == ["system", "system", "user"]
    assert call["messages"][0]["content"] == SYSTEM_PROMPT  # same prompt as the Anthropic path
    assert call["messages"][1]["content"] == NO_WEB_SEARCH_NOTE
    assert "<problem>" in call["messages"][2]["content"]
    assert "tools" not in call


def test_invalid_json_then_valid_is_retried_once_with_nudge() -> None:
    ai, calls = _client(_resp("Sure! Here is the analysis."), _resp(json.dumps(GOOD)))
    assert ai.analyze("t", "d", "c").result.complexity == "easy"
    assert len(calls.calls) == 2
    retry = calls.calls[1]["messages"]
    assert retry[-2] == {"role": "assistant", "content": "Sure! Here is the analysis."}
    assert "Return valid JSON only" in retry[-1]["content"]


def test_invalid_json_twice_fails() -> None:
    ai, _ = _client(_resp("{broken"), _resp('{"summary": "missing fields"}'))
    with pytest.raises(AIAnalysisError, match="invalid analysis"):
        ai.analyze("t", "d", "c")


def test_timeout_becomes_friendly_error() -> None:
    ai, _ = _client(groq.APITimeoutError(request=_REQUEST))
    with pytest.raises(AIAnalysisError, match="timed out"):
        ai.analyze("t", "d", "c")


def test_rate_limit_becomes_friendly_error() -> None:
    ai, _ = _client(_status_error(groq.RateLimitError, 429))
    with pytest.raises(AIAnalysisError, match="rate limited"):
        ai.analyze("t", "d", "c")


def test_auth_and_connection_errors_become_friendly_errors() -> None:
    ai, _ = _client(_status_error(groq.AuthenticationError, 401))
    with pytest.raises(AIAnalysisError, match="not configured correctly"):
        ai.analyze("t", "d", "c")
    ai, _ = _client(groq.APIConnectionError(request=_REQUEST))
    with pytest.raises(AIAnalysisError, match="Could not reach"):
        ai.analyze("t", "d", "c")


def test_truncated_response_is_a_failure() -> None:
    ai, _ = _client(_resp('{"summary": "cut', finish="length"))
    with pytest.raises(AIAnalysisError, match="cut off"):
        ai.analyze("t", "d", "c")


# --------------------------------------------------------------------------- config + factory

BASE = {
    "database_url": "postgresql+psycopg://u:p@localhost/db",
    "jwt_secret": "x" * 40,
    "auth_mode": "mock",
    "mock_google_secret": "m" * 40,
}


@pytest.mark.parametrize(
    "overrides",
    [
        {"groq_api_key": ""},
        {"groq_api_key": "your-groq-api-key"},  # placeholder from .env.example
        {"groq_api_key": "k" * 40, "groq_model": " "},
    ],
)
def test_groq_mode_requires_key_and_model(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**BASE, "ai_mode": "groq", **overrides})  # type: ignore[call-arg]


def test_groq_mode_valid_config() -> None:
    s = Settings(_env_file=None, **{**BASE, "ai_mode": "groq", "groq_api_key": "k" * 40})  # type: ignore[call-arg]
    assert s.groq_model == "openai/gpt-oss-120b"


def test_factory_selects_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "groq_api_key", "k" * 40)
    monkeypatch.setattr(settings, "ai_mode", "groq")
    assert isinstance(ai_analysis.get_analysis_ai(), GroqAnalysisAI)
    monkeypatch.setattr(settings, "ai_mode", "mock")
    assert isinstance(ai_analysis.get_analysis_ai(), MockAnalysisAI)
