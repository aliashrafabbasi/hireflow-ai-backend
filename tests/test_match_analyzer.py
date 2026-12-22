import json
from types import SimpleNamespace

import httpx
import pytest
from groq import BadRequestError

from app.services import match_analyzer as ma


class FakeClient:
    """Stands in for the Groq client. `reply` is the JSON the 'AI' returns."""

    def __init__(self, reply: dict, reject_seed: bool = False):
        self.reply = reply
        self.reject_seed = reject_seed
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.reject_seed and "seed" in kwargs:
            req = httpx.Request("POST", "http://x")
            raise BadRequestError(
                "seed not supported",
                response=httpx.Response(400, request=req),
                body=None,
            )
        msg = SimpleNamespace(content=json.dumps(self.reply))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


@pytest.fixture
def use_client(monkeypatch):
    def _use(reply, **kw):
        fake = FakeClient(reply, **kw)
        monkeypatch.setattr(ma, "client", fake)
        return fake

    return _use


RESUME = ["Python", "FastAPI", "PostgreSQL", "Docker Compose", "Git"]


def test_confident_match_rules():
    assert ma._confident_match("Docker", RESUME)  # whole word inside "Docker Compose"
    assert ma._confident_match("python", RESUME)  # case-insensitive
    assert ma._confident_match("Node.js", ["nodejs"])  # punctuation ignored
    assert not ma._confident_match("R", ["React"])  # short names never by containment
    assert not ma._confident_match("SQL", ["PostgreSQL"])  # left to the AI
    assert not ma._confident_match("unit testing", RESUME)


def test_all_confirmed_skips_ai(use_client):
    fake = use_client({})
    out = ma.analyze_match(RESUME, ["Python", "Docker", "Git"])
    assert out["match_score"] == 100.0
    assert out["missing_skills"] == []
    assert out["scoring_mode"] == "exact"
    assert fake.calls == []  # AI never called


def test_score_is_computed_in_code_not_by_ai(use_client):
    # The AI "claims" a score of 5; it must be ignored.
    use_client({"match_score": 5, "matched_skills": [], "explanation": "x"})
    out = ma.analyze_match(RESUME, ["Python", "FastAPI", "unit testing", "AWS"])
    assert out["matched_skills"] == ["Python", "FastAPI"]
    assert out["missing_skills"] == ["unit testing", "AWS"]
    assert out["match_score"] == 50.0
    assert out["scoring_mode"] == "ai_assisted"


def test_ai_can_rescue_unclear_skill(use_client):
    use_client({"matched_skills": ["sql"], "explanation": "Postgres implies SQL"})
    out = ma.analyze_match(RESUME, ["Python", "SQL"])
    assert out["matched_skills"] == ["Python", "SQL"]
    assert out["match_score"] == 100.0


def test_extra_ai_skills_are_ignored(use_client):
    use_client({"matched_skills": ["Kubernetes", "Terraform"], "explanation": ""})
    out = ma.analyze_match(RESUME, ["Python", "unit testing"])
    assert out["matched_skills"] == ["Python"]
    assert out["missing_skills"] == ["unit testing"]
    assert out["match_score"] == 50.0


def test_ai_cannot_unmatch_confirmed_skill(use_client):
    use_client({"matched_skills": [], "missing_skills": ["Python"], "explanation": ""})
    out = ma.analyze_match(RESUME, ["Python", "AWS"])
    assert "Python" in out["matched_skills"]


def test_same_input_same_result(use_client):
    use_client({"matched_skills": ["SQL"], "explanation": "ok"})
    a = ma.analyze_match(RESUME, ["Python", "SQL", "AWS", "unit testing"])
    b = ma.analyze_match(RESUME, ["Python", "SQL", "AWS", "unit testing"])
    assert a == b


def test_recommendations_only_for_missing(use_client):
    use_client(
        {
            "matched_skills": [],
            "recommendations": [
                {"skill": "AWS", "resource": "AWS docs"},
                {"skill": "Python", "resource": "should be dropped"},
            ],
        }
    )
    out = ma.analyze_match(RESUME, ["Python", "AWS"])
    assert [r["skill"] for r in out["recommendations"]] == ["AWS"]


def test_seed_rejected_retries_without_seed(use_client):
    fake = use_client({"matched_skills": []}, reject_seed=True)
    out = ma.analyze_match(RESUME, ["Python", "AWS"])
    assert out["missing_skills"] == ["AWS"]
    assert "seed" in fake.calls[0] and "seed" not in fake.calls[1]


def test_no_job_skills_does_not_crash(use_client):
    use_client({})
    out = ma.analyze_match(RESUME, [])
    assert out["match_score"] == 0.0
