from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class SkillItem(BaseModel):
    name: str
    source: Literal["stated", "inferred"] = "stated"
    importance: Literal["required", "preferred"] = "required"

    @field_validator("source", mode="before")
    @classmethod
    def _clean_source(cls, v):
        v = str(v or "stated").strip().lower()
        return v if v in ("stated", "inferred") else "stated"

    @field_validator("importance", mode="before")
    @classmethod
    def _clean_importance(cls, v):
        v = str(v or "required").strip().lower()
        return v if v in ("required", "preferred") else "required"


class JobAnalysis(BaseModel):
    skills: list[SkillItem]

    @field_validator("skills", mode="before")
    @classmethod
    def _coerce_skills(cls, v):
        # Accept plain strings too, so an older/simpler model answer still works.
        items = []
        for entry in v or []:
            if isinstance(entry, str):
                entry = {"name": entry}
            if isinstance(entry, dict) and str(entry.get("name", "")).strip():
                items.append(entry)
        return items


class JobAnalysisResponse(BaseModel):
    job_id: UUID
    skills: list[str]
    skill_details: list[SkillItem] = Field(default_factory=list)
