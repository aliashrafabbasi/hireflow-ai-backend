from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.job_analysis import SkillItem


class JobCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    company: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=50000)


class JobResponse(BaseModel):
    id: UUID
    title: str
    company: str
    description: str
    created_by_id: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime
    skills: list[str] = Field(default_factory=list)
    skill_details: list[SkillItem] = Field(default_factory=list)

    model_config = ConfigDict(
        from_attributes=True
    )
