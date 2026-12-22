import io

import fitz
import pytest

from app.core.exceptions import ResumeFileError
from app.schemas.resume_analysis import ResumeAnalysis
from app.services.resume_parser import extract_resume_text


def _pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_pdf_text_is_extracted():
    assert "Python developer" in extract_resume_text(_pdf_bytes("Python developer"))


def test_docx_text_is_extracted():
    docx = pytest.importorskip("docx")
    document = docx.Document()
    document.add_paragraph("Registered nurse with BLS certification")
    buf = io.BytesIO()
    document.save(buf)
    assert "Registered nurse" in extract_resume_text(buf.getvalue())


def test_scanned_pdf_without_text_is_rejected():
    with pytest.raises(ResumeFileError):
        extract_resume_text(_pdf_bytes(""))


def test_unsupported_and_legacy_files_are_rejected():
    with pytest.raises(ResumeFileError) as plain:
        extract_resume_text(b"just some text")
    assert plain.value.status_code == 415
    with pytest.raises(ResumeFileError) as legacy:
        extract_resume_text(b"\xd0\xcf\x11\xe0" + b"\x00" * 32)
    assert legacy.value.status_code == 415


def test_resume_analysis_accepts_partial_or_null_ai_output():
    analysis = ResumeAnalysis.model_validate(
        {"candidate_name": None, "skills": ["Python", " ", None, "SQL"], "email": None}
    )
    assert analysis.candidate_name == ""
    assert analysis.skills == ["Python", "SQL"]
    assert analysis.experience == []
