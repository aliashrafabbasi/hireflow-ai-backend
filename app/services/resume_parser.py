import io
from datetime import datetime

import fitz
from sqlalchemy.orm import Session

from app.core.exceptions import ResumeFileError
from app.models.resume import Resume
from app.services.resume_analyzer import analyze_resume_text
from app.services.resume_skill import save_resume_skills


def extract_resume_text(file_content: bytes) -> str:
    """Extract text from a PDF or DOCX CV. Raises ResumeFileError if unreadable."""
    head = (file_content or b"")[:8]

    if head.startswith(b"%PDF"):
        try:
            doc = fitz.open(stream=file_content, filetype="pdf")
            try:
                text = "".join(page.get_text() for page in doc)
            finally:
                doc.close()
        except Exception as exc:
            raise ResumeFileError("This PDF could not be read. Try another file.") from exc

    elif head.startswith(b"PK"):  # DOCX is a zip container
        try:
            from docx import Document
        except ImportError as exc:
            raise ResumeFileError(
                "DOCX support is not installed on the server (pip install python-docx).",
                status_code=415,
            ) from exc
        try:
            document = Document(io.BytesIO(file_content))
            parts = [p.text for p in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.extend(cell.text for cell in row.cells)
            text = "\n".join(parts)
        except Exception as exc:
            raise ResumeFileError("This DOCX could not be read. Try another file.") from exc

    elif head.startswith(b"\xd0\xcf\x11\xe0"):  # legacy .doc
        raise ResumeFileError(
            "Old .doc files are not supported. Please upload a PDF or DOCX.",
            status_code=415,
        )
    else:
        raise ResumeFileError(
            "Unsupported file type. Please upload a PDF or DOCX CV.",
            status_code=415,
        )

    text = text.strip()
    if not text:
        raise ResumeFileError(
            "No readable text found. Scanned/image-only CVs are not supported yet."
        )
    return text


def process_resume(
    db: Session,
    resume: Resume,
):
    try:
        extracted_text = extract_resume_text(resume.file_content)

        analysis = analyze_resume_text(extracted_text)

        resume.extracted_text = extracted_text
        resume.candidate_name = (analysis.candidate_name or "").strip()[:255] or None
        resume.processing_status = "completed"
        resume.parsed_at = datetime.utcnow()

        save_resume_skills(
            db=db,
            resume_id=resume.id,
            skills=analysis.skills,
        )

        db.commit()
        db.refresh(resume)

        return resume

    except Exception:
        # The session may be in a failed state: roll back before saving status.
        db.rollback()
        resume.processing_status = "failed"
        db.commit()
        raise
