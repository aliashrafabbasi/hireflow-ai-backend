"""Deterministic clean-up of AI-extracted job skills.

The model sometimes ignores prompt rules, so the important ones are enforced here:
- years of experience are never skills
- for SKILLS THE AI MADE UP (source == "inferred"), drop country/field-specific
  credentials (degrees, licences, certifications) and generic soft skills,
  because HR never asked for them and they would unfairly lower candidate scores
- only a few inferred skills may be "required"; the rest become "preferred"
Skills that come from the job text itself ("stated") are never touched, except years.
"""

from __future__ import annotations

import re

from app.schemas.job_analysis import SkillItem

MAX_INFERRED_REQUIRED = 5

_YEARS_RE = re.compile(r"\b\d+\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)\b", re.I)

_CREDENTIAL_RE = re.compile(
    r"\b(degree|bachelor'?s?|master'?s?|b\.?sc|m\.?sc|phd|diploma|licen[cs]e[sd]?|"
    r"licensure|certificat\w*|certified|CPA|GAAP|BSN|RN)\b",
    re.I,
)

_SOFT_SKILL_PARTS = (
    "communication",
    "teamwork",
    "team work",
    "team player",
    "collaboration",
    "problem solving",
    "problem-solving",
    "critical thinking",
    "attention to detail",
    "analytical",
    "organizational",
    "organisational",
    "time management",
    "adaptab",
    "flexib",
    "work ethic",
    "interpersonal",
    "decision making",
    "decision-making",
    "self-motivat",
    "motivated",
    "multitask",
)


def _is_soft_skill(name: str) -> bool:
    low = name.lower()
    return any(part in low for part in _SOFT_SKILL_PARTS)


def clean_skills(items: list[SkillItem]) -> list[SkillItem]:
    cleaned: list[SkillItem] = []

    for item in items:
        name = item.name.strip()
        if not name:
            continue
        if _YEARS_RE.search(name):
            continue
        if item.source == "inferred" and (
            _CREDENTIAL_RE.search(name) or _is_soft_skill(name)
        ):
            continue
        cleaned.append(item.model_copy(update={"name": name}))

    # Cap how many AI-made skills can be "required".
    inferred_required = 0
    for idx, item in enumerate(cleaned):
        if item.source == "inferred" and item.importance == "required":
            inferred_required += 1
            if inferred_required > MAX_INFERRED_REQUIRED:
                cleaned[idx] = item.model_copy(update={"importance": "preferred"})

    # Never return an empty list just because everything was filtered out.
    return cleaned or [i for i in items if i.name.strip()]
