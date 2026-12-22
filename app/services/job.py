import logging
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import LLMRateLimitError
from app.models.job import Job
from app.models.user import User
from app.repositories import job as job_repository
from app.repositories import job_skill as job_skill_repository
from app.schemas.job import JobCreate, JobResponse
from app.schemas.job_analysis import JobAnalysisResponse, SkillItem
from app.services.job_analyzer import analyze_job_text

logger = logging.getLogger(__name__)


def _to_response(job: Job, created_by_name: str | None = None) -> JobResponse:
    return JobResponse(
        id=job.id,
        title=job.title,
        company=job.company,
        description=job.description,
        created_by_id=job.created_by_id,
        created_by_name=created_by_name,
        created_at=job.created_at,
        updated_at=job.updated_at,
        skills=[s.skill for s in (job.skills or []) if s.skill],
        skill_details=[
            SkillItem(name=s.skill, source=s.source, importance=s.importance)
            for s in (job.skills or [])
            if s.skill
        ],
    )


def _build_creator_name_map(db: Session, jobs: list[Job]) -> dict[str, str]:
    creator_ids = [job.created_by_id for job in jobs if job.created_by_id is not None]
    if not creator_ids:
        return {}

    users = (
        db.query(User)
        .filter(User.id.in_(creator_ids))
        .all()
    )
    return {str(user.id): user.full_name for user in users}


def _load_job(db: Session, job_id: UUID) -> Job | None:
    return (
        db.query(Job)
        .options(joinedload(Job.skills))
        .filter(Job.id == job_id)
        .first()
    )


def create_job(
    db: Session,
    job_data: JobCreate,
    created_by_id: UUID | None = None,
):
    job = job_repository.create_job(
        db,
        job_data,
        created_by_id=created_by_id,
    )

    # Auto-extract & save skills (same as POST /jobs/{id}/analyze).
    # The job is already saved: if the AI fails, keep the job and let the user
    # click "Re-analyze skills" later instead of failing the whole request.
    try:
        analyze_job(db, job.id)
    except LLMRateLimitError as exc:
        logger.warning("Skill analysis skipped for job %s: %s", job.id, exc.message)
    except Exception:
        logger.exception("Skill analysis failed for job %s", job.id)

    loaded = _load_job(db, job.id)
    created_by_name = None
    if loaded and loaded.created_by_id:
        creator = db.query(User).filter(User.id == loaded.created_by_id).first()
        created_by_name = creator.full_name if creator else None
    return _to_response(loaded, created_by_name) if loaded else None


def get_jobs(
    db: Session,
    created_by_id: UUID | None = None,
):
    query = (
        db.query(Job)
        .options(joinedload(Job.skills))
        .order_by(Job.created_at.desc())
    )

    if created_by_id is not None:
        query = query.filter(Job.created_by_id == created_by_id)

    jobs = query.all()
    creator_name_map = _build_creator_name_map(db, jobs)
    return [
        _to_response(job, creator_name_map.get(str(job.created_by_id)))
        for job in jobs
    ]


def get_jobs_by_creator(
    db: Session,
    created_by_id: UUID,
):
    jobs = (
        db.query(Job)
        .options(joinedload(Job.skills))
        .filter(Job.created_by_id == created_by_id)
        .order_by(Job.created_at.desc())
        .all()
    )
    return [_to_response(j) for j in jobs]


def get_job_by_id(
    db: Session,
    job_id: UUID,
):
    job = _load_job(db, job_id)
    if not job:
        return None

    created_by_name = None
    if job.created_by_id:
        creator = db.query(User).filter(User.id == job.created_by_id).first()
        created_by_name = creator.full_name if creator else None

    return _to_response(job, created_by_name)


def delete_job(
    db: Session,
    job_id: UUID,
):
    job = job_repository.get_job_by_id(
        db,
        job_id,
    )

    if not job:
        return None

    job_repository.delete_job(
        db,
        job,
    )

    return job


def analyze_job(
    db: Session,
    job_id: UUID,
):
    job = job_repository.get_job_by_id(
        db,
        job_id,
    )

    if not job:
        return None

    # purani skills delete
    job_skill_repository.delete_job_skills(
        db,
        job.id,
    )

    analysis = analyze_job_text(
        job.description,
    )

    # De-duplicate by name (case-insensitive), keep the first occurrence
    seen: set[str] = set()
    items: list[SkillItem] = []
    for item in analysis.skills:
        key = item.name.strip().lower()
        if key and key not in seen:
            seen.add(key)
            items.append(item)

    job_skill_repository.create_job_skill_items(
        db,
        job.id,
        items,
    )

    return JobAnalysisResponse(
        job_id=job.id,
        skills=[i.name.strip() for i in items],
        skill_details=items,
    )
