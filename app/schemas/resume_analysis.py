from pydantic import BaseModel, Field, field_validator


class ExperienceItem(BaseModel):
    company: str = ""
    role: str = ""
    duration: str = ""


class EducationItem(BaseModel):
    degree: str = ""
    institution: str = ""
    duration: str = ""


class ProjectItem(BaseModel):
    name: str = ""
    tech_stack: list[str] = Field(default_factory=list)


class ResumeAnalysis(BaseModel):
    candidate_name: str = ""
    email: str = ""
    phone: str = ""
    title: str = ""

    skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)

    experience: list[ExperienceItem] = Field(default_factory=list)

    @field_validator("candidate_name", "email", "phone", "title", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return "" if v is None else str(v)

    @field_validator("education", "projects", "experience", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v

    @field_validator("skills", mode="before")
    @classmethod
    def _clean_skills(cls, v):
        if v is None:
            return []
        return [s.strip() for s in v if isinstance(s, str) and s.strip()]
