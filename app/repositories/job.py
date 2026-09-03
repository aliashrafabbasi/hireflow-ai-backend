from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.job import Job
from app.schemas.job import JobCreate


def create_job(
    db: Session,
    job_data: JobCreate,
    created_by_id: UUID | None = None,
) -> Job:
    job = Job(
        title=job_data.title,
        company=job_data.company,
        description=job_data.description,
        created_by_id=created_by_id,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


def get_jobs(
    db: Session,
):
    return (
        db.query(Job)
        .options(joinedload(Job.skills))
        .order_by(Job.created_at.desc())
        .all()
    )


def get_jobs_by_creator(
    db: Session,
    created_by_id: UUID,
):
    return (
        db.query(Job)
        .options(joinedload(Job.skills))
        .filter(Job.created_by_id == created_by_id)
        .order_by(Job.created_at.desc())
        .all()
    )


def get_job_by_id(
    db: Session,
    job_id: UUID,
):
    return (
        db.query(Job)
        .options(joinedload(Job.skills))
        .filter(Job.id == job_id)
        .first()
    )


def delete_job(
    db: Session,
    job: Job,
):
    db.delete(job)
    db.commit()
