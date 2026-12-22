from uuid import UUID

from pydantic import BaseModel, Field


class CareerChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    # No per-message cap: the coach's own long replies come back as history.
    # The service trims history to a safe total size instead of rejecting it.
    content: str = Field(min_length=1)


class CareerChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    resume_id: UUID | None = None
    history: list[CareerChatMessage] = Field(default_factory=list, max_length=100)


class CareerChatResponse(BaseModel):
    response: str
