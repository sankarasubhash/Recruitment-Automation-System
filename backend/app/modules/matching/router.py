"""HTTP endpoints for candidate-job matching."""

import re

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from groq import GroqError
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models.application import Application
from app.models.candidate import Candidate
from app.models.resume import ParseStatus, Resume
from app.schemas.common import APIResponse
from app.modules.matching.schemas import MatchData
from app.modules.matching.service import (
    calculate_match,
    extract_job_requirements,
    extract_resume_details,
    generate_ai_analysis,
)

router = APIRouter()

_SAMPLE_JOB_DESCRIPTION = (
    "Sample job: Python backend engineer with FastAPI, PostgreSQL, and Docker "
    "experience. Minimum experience: 3 years."
)
_MATCH_RESULTS: dict[int, APIResponse[MatchData]] = {}


def _mask_candidate_name(text: str, full_name: str) -> str:
    """Replace the candidate's full name and name parts before sending text to Groq."""
    if not text or not full_name:
        return text

    masked = text
    names = [full_name.strip()]
    names.extend(part for part in re.split(r"\s+", full_name.strip()) if len(part) >= 2)
    names = sorted(set(names), key=len, reverse=True)
    for name in names:
        if name:
            masked = re.sub(
                rf"(?<!\w){re.escape(name)}(?!\w)",
                "[REDACTED]",
                masked,
                flags=re.IGNORECASE,
            )
    return masked


def _match_application(
    db: Session,
    application_id: int,
) -> APIResponse[MatchData]:
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")

    if application.resume_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Application has no parsed resume.",
        )

    resume = db.get(Resume, application.resume_id)
    if (
        resume is None
        or resume.parse_status != ParseStatus.PARSED.value
        or not resume.raw_text
        or not resume.raw_text.strip()
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Application has no parsed resume.",
        )

    candidate = db.get(Candidate, application.candidate_id)
    resume_text = _mask_candidate_name(
        resume.raw_text,
        candidate.full_name if candidate is not None else "",
    )

    job = extract_job_requirements(_SAMPLE_JOB_DESCRIPTION)
    resume_details = extract_resume_details(resume_text)
    match = calculate_match(job, resume_details)
    experience = {
        "candidate_years": resume_details["experience_years"],
        "required_years": job["min_experience_years"],
    }
    match_details = {
        "extracted_skills": resume_details["skills"],
        "required_skills": job["required_skills"],
        **match,
        "experience": experience,
    }
    ai_analysis = generate_ai_analysis(match_details)

    return APIResponse[MatchData](
        message=(
            f"Match computed from the parsed resume. "
            f"A sample job description was used because no Job model exists yet."
        ),
        data=MatchData(**match_details, ai_analysis=ai_analysis),
    )


def _error_response(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "message": message, "data": None},
    )


@router.post(
    "/applications/{application_id}/match",
    response_model=APIResponse[MatchData],
)
def create_application_match(
    application_id: int,
    db: Session = Depends(get_db),
) -> APIResponse[MatchData] | JSONResponse:
    """Compute an application match using its parsed resume and a sample job."""
    try:
        result = _match_application(db, application_id)
    except GroqError:
        return _error_response(
            502,
            "Groq matching service failed; no match result was stored.",
        )
    except RuntimeError:
        return _error_response(
            503,
            "Matching service is not configured; no match result was stored.",
        )
    except ValueError:
        return _error_response(
            502,
            "Groq returned invalid matching data; no match result was stored.",
        )

    _MATCH_RESULTS[application_id] = result
    return result


@router.get(
    "/applications/{application_id}/match",
    response_model=APIResponse[MatchData],
)
def get_application_match(
    application_id: int,
) -> APIResponse[MatchData] | JSONResponse:
    """Return the previously computed match without calling Groq."""
    result = _MATCH_RESULTS.get(application_id)
    if result is None:
        return _error_response(
            404,
            f"No match result found for application {application_id}.",
        )
    return result
