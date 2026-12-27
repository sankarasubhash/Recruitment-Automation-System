"""Resume upload, storage and parsing."""

import hashlib
import io
import logging
import os
import uuid
import zipfile

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.candidate import Candidate
from app.models.resume import ParseStatus, Resume
from app.services.resume_parser import (
    ResumeParseError,
    enrich_resume_with_ai,
    extract_text,
    parse_resume,
)
from app.services.storage_service import StorageError, get_storage

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf": "application/pdf", ".docx": (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)}
MAX_TEXT_CHARS = 200_000


def _bad(code: int, msg: str) -> HTTPException:
    return HTTPException(code, msg)


def _looks_like(data: bytes, ext: str) -> bool:
    """Check the file signature so a renamed .exe/.txt is not accepted."""
    if ext == ".pdf":
        return b"%PDF-" in data[:1024]
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            return "word/document.xml" in zf.namelist()
    except zipfile.BadZipFile:
        return False


def _merge_into_candidate(candidate: Candidate, parsed_data: dict) -> None:
    """Fill profile gaps from the resume; never overwrite what the user typed."""
    if not candidate.phone and parsed_data.get("phone"):
        candidate.phone = parsed_data["phone"]
    if candidate.total_experience_years is None and parsed_data.get("total_experience_years") is not None:
        candidate.total_experience_years = parsed_data["total_experience_years"]
    if not candidate.skills and parsed_data.get("skills"):
        candidate.skills = parsed_data["skills"]
    if not candidate.education and parsed_data.get("education"):
        candidate.education = parsed_data["education"]


def upload_resume(db: Session, candidate_id: int, file: UploadFile) -> Resume:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise _bad(status.HTTP_404_NOT_FOUND, "Candidate not found.")

    filename = os.path.basename((file.filename or "").replace("\\", "/")).strip()
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise _bad(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF and DOCX files are allowed.")

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise _bad(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File is larger than {settings.max_upload_size_mb} MB.",
        )
    if not data:
        raise _bad(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty.")
    if not _looks_like(data, ext):
        raise _bad(status.HTTP_400_BAD_REQUEST, f"File content does not look like a valid {ext[1:].upper()}.")

    key = f"temporary/{candidate.id}/{uuid.uuid4().hex}{ext}"
    try:
        storage = get_storage()
        storage.save(key, data)
    except StorageError as exc:
        logger.exception("Resume storage failed")
        raise _bad(status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not store the file.") from exc

    resume = Resume(
        candidate_id=candidate.id,
        original_filename=filename[:255],
        content_type=ALLOWED_EXTENSIONS[ext],
        file_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        storage_backend=storage.name,
        storage_path=key,
        parse_status=ParseStatus.PENDING.value,
    )

    try:
        text = extract_text(data, ext)
        if not text.strip():
            raise ResumeParseError(
                "No text found. The file may be a scanned image; upload a text-based PDF or DOCX."
            )
        parsed, ai_enriched = enrich_resume_with_ai(text, parse_resume(text))
        parsed_data = parsed.model_dump()
        parsed_data["ai_enriched"] = ai_enriched
        parsed_data["email_matches_profile"] = (
            parsed.email is not None and parsed.email.lower() == candidate.email
        )
        resume.raw_text = text[:MAX_TEXT_CHARS]
        resume.parsed_data = parsed_data
        resume.parse_status = ParseStatus.PARSED.value
        _merge_into_candidate(candidate, parsed_data)
    except ResumeParseError as exc:
        resume.parse_status = ParseStatus.FAILED.value
        resume.parse_error = str(exc)[:500]
    except Exception:  # parser must never break an upload
        logger.exception("Unexpected resume parse failure")
        resume.parse_status = ParseStatus.FAILED.value
        resume.parse_error = "Unexpected error while reading the file."

    try:
        db.add(resume)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(key)  # do not leave orphan files
        raise
    db.refresh(resume)
    return resume


def get_resume(db: Session, resume_id: int) -> Resume:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise _bad(status.HTTP_404_NOT_FOUND, "Resume not found.")
    return resume


def read_resume_file(db: Session, resume_id: int) -> tuple[bytes, str, str]:
    """Return (bytes, original filename, content type) for a stored resume."""
    resume = get_resume(db, resume_id)
    try:
        data = get_storage().read(resume.storage_path)
    except (StorageError, FileNotFoundError) as exc:
        raise _bad(status.HTTP_404_NOT_FOUND, "Resume file not found in storage.") from exc
    return data, resume.original_filename, resume.content_type
