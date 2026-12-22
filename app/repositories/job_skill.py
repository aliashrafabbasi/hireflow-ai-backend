from uuid import UUID

from sqlalchemy.orm import Session

from app.models.job_skill import JobSkill


def create_job_skills(
    db: Session,
    job_id: UUID,
    skills: list[str],
):
    job_skills = [
        JobSkill(
            job_id=job_id,
            skill=skill.strip(),
        )
        for skill in skills
    ]

    db.add_all(job_skills)
    db.commit()

    return job_skills


def create_job_skill_items(
    db: Session,
    job_id: UUID,
    items: list,
):
    """Save skills with metadata. Items need .name, .source and .importance."""
    job_skills = [
        JobSkill(
            job_id=job_id,
            skill=item.name.strip()[:100],
            source=item.source,
            importance=item.importance,
        )
        for item in items
    ]

    db.add_all(job_skills)
    db.commit()

    return job_skills


def get_job_skills(
    db: Session,
    job_id: UUID,
):
    return (
        db.query(JobSkill)
        .filter(
            JobSkill.job_id == job_id
        )
        .all()
    )


def delete_job_skills(
    db: Session,
    job_id: UUID,
):
    db.query(JobSkill).filter(
        JobSkill.job_id == job_id
    ).delete()

    db.commit()