from datetime import date

import pytest

from app.services.resume_parser import ResumeParseError, extract_text, parse_resume
from tests.conftest import SAMPLE_RESUME_LINES, make_docx, make_pdf

TEXT = "\n".join(SAMPLE_RESUME_LINES)


def test_parse_basic_fields():
    p = parse_resume(TEXT, today=date(2026, 12, 24))
    assert p.full_name == "Arjun Kumar"
    assert p.email == "arjun.kumar@example.com"
    assert p.phone and p.phone.replace(" ", "").endswith("9876543210")
    assert "Python" in p.skills and "FastAPI" in p.skills
    assert "GitHub" not in p.skills  # only appears inside a profile URL
    assert p.total_experience_years == 5.0
    assert any("Anna University" in e for e in p.education)


def test_parse_date_ranges_when_no_explicit_years():
    text = "Jane Doe\njane@x.io\n\nEXPERIENCE\nDev, Acme\nJan 2020 - Dec 2021\nSenior Dev, Beta\nJan 2022 - Present\n"
    p = parse_resume(text, today=date(2024, 1, 1))
    assert p.total_experience_years == pytest.approx(4.0, abs=0.2)


def test_parse_empty_text_returns_nothing():
    p = parse_resume("")
    assert p.email is None and p.full_name is None and p.skills == []


def test_extract_text_docx_and_pdf():
    assert "ARJUN KUMAR" in extract_text(make_docx(), ".docx")
    assert "ARJUN KUMAR" in extract_text(make_pdf(), ".pdf")


def test_extract_text_corrupt_file_raises():
    with pytest.raises(ResumeParseError):
        extract_text(b"%PDF-1.4 garbage", ".pdf")
    with pytest.raises(ResumeParseError):
        extract_text(b"not a zip", ".docx")
