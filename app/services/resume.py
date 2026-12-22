from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.exceptions import ResumeFileError
from app.repositories.resume import (
    create_resume,
    delete_resume as delete_resume_row,
    get_resume_by_id,
    get_staff_resume_by_id,
    get_resumes,
    get_resumes_by_user,
)

from app.services.resume_parser import extract_resume_text, process_resume


MAX_RESUME_BYTES = 10 * 1024 * 1024  # 10 MB


def upload_resume(
    db: Session,
    user,
    file: UploadFile,
):
    file_data = {
        "original_filename": (file.filename or "resume")[-255:],
        "file_content": file.file.read(),
        "file_type": file.content_type or "application/octet-stream",
    }
    file_data["file_size"] = len(file_data["file_content"])

    if file_data["file_size"] == 0:
        raise ResumeFileError("The uploaded file is empty.")
    if file_data["file_size"] > MAX_RESUME_BYTES:
        raise ResumeFileError("File is too large (max 10 MB).", status_code=413)

    # Reject unreadable files BEFORE saving, so broken uploads don't clutter the CV list.
    extract_resume_text(file_data["file_content"])

    resume = create_resume(
        db=db,
        user_id=user.id,
        file_data=file_data,
    )

    resume = process_resume(
        db=db,
        resume=resume,
    )

    return resume


def get_all_resumes(
    db: Session,
):
    return get_resumes(db)


def get_user_resumes(
    db: Session,
    user_id: UUID,
):
    return get_resumes_by_user(db, user_id)


def get_resume(
    db: Session,
    resume_id: UUID,
):
    return get_staff_resume_by_id(
        db,
        resume_id,
    )


def delete_resume(
    db: Session,
    resume_id: UUID,
):
    resume = get_staff_resume_by_id(db, resume_id)
    if not resume:
        return None

    deleted = delete_resume_row(db, resume_id)
    return deleted
