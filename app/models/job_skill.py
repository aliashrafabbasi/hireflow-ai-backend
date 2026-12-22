import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.job import Job


class JobSkill(Base):
    __tablename__ = "job_skills"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    skill: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # "stated" = taken from the job text, "inferred" = AI suggestion for a short/vague JD
    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="stated",
        server_default="stated",
    )

    # "required" = must-have, "preferred" = nice-to-have
    importance: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="required",
        server_default="required",
    )

    job: Mapped["Job"] = relationship(
        back_populates="skills",
    )