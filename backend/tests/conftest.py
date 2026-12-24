"""Shared fixtures: in-memory SQLite DB, temp file storage, sample resumes."""

import io
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (register tables on Base.metadata)
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app

SAMPLE_RESUME_LINES = [
    "ARJUN KUMAR",
    "arjun.kumar@example.com | +91 98765 43210",
    "linkedin.com/in/arjunkumar | github.com/arjunk",
    "",
    "SUMMARY",
    "Backend engineer with 5+ years of experience building APIs.",
    "",
    "SKILLS",
    "Python, FastAPI, PostgreSQL, Docker, AWS, Git",
    "",
    "EDUCATION",
    "B.Tech in Computer Science, Anna University, 2015 - 2019",
]


def make_docx(lines=SAMPLE_RESUME_LINES) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_pdf(lines=SAMPLE_RESUME_LINES) -> bytes:
    """Build a minimal single-page text PDF without extra dependencies."""

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 11 Tf 14 TL 50 780 Td\n"
    for line in lines:
        content += f"({esc(line)}) Tj T*\n"
    content += "ET"
    stream = content.encode("latin-1")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)
    return bytes(out)


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "local_storage_root", str(tmp_path / "resumes"))
    monkeypatch.setattr(settings, "storage_backend", "local")

    def _get_db():
        yield db_session

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def candidate(client):
    r = client.post(
        "/api/v1/candidates",
        json={"full_name": "Arjun Kumar", "email": "Arjun.Kumar@Example.com"},
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]
