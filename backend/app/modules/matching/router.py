"""HTTP endpoints for candidate-job matching."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from groq import GroqError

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
_SAMPLE_RESUME_TEXT = (
    "Sample resume: Backend engineer with 4 years of experience using Python, "
    "FastAPI, and PostgreSQL. Familiar with Git and automated testing."
)
_MATCH_RESULTS: dict[str, APIResponse[MatchData]] = {}


def _match_application(application_id: str) -> APIResponse[MatchData]:
    job = extract_job_requirements(_SAMPLE_JOB_DESCRIPTION)
    resume = extract_resume_details(_SAMPLE_RESUME_TEXT)
    match = calculate_match(job, resume)
    experience = {
        "candidate_years": resume["experience_years"],
        "required_years": job["min_experience_years"],
    }
    match_details = {
        "extracted_skills": resume["skills"],
        "required_skills": job["required_skills"],
        **match,
        "experience": experience,
    }
    ai_analysis = generate_ai_analysis(match_details)

    return APIResponse[MatchData](
        message=(
            f"Sample data used; application {application_id} has no stored job or "
            "resume data."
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
    application_id: str,
) -> APIResponse[MatchData] | JSONResponse:
    """Compute an application match using sample data until records are available."""
    try:
        result = _match_application(application_id)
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
    application_id: str,
) -> APIResponse[MatchData] | JSONResponse:
    """Return the previously computed match without calling Groq."""
    result = _MATCH_RESULTS.get(application_id)
    if result is None:
        return _error_response(
            404,
            f"No match result found for application {application_id}.",
        )
    return result
