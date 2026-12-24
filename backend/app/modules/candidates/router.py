"""Candidate endpoints: registration and profile."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.modules.candidates import service
from app.modules.candidates.schemas import (
    CandidateCreate,
    CandidateDetail,
    CandidateRead,
    CandidateUpdate,
)
from app.schemas.common import APIResponse

router = APIRouter()


@router.post("", response_model=APIResponse[CandidateRead], status_code=status.HTTP_201_CREATED)
def register_candidate(payload: CandidateCreate, db: Session = Depends(get_db)):
    candidate = service.create_candidate(db, payload)
    return APIResponse(success=True, message="Candidate registered.", data=candidate)


@router.get("", response_model=APIResponse[list[CandidateRead]])
def list_candidates(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=100, description="Search name or email"),
    db: Session = Depends(get_db),
):
    return APIResponse(
        success=True, message="OK", data=service.list_candidates(db, skip=skip, limit=limit, q=q)
    )


@router.get("/{candidate_id}", response_model=APIResponse[CandidateDetail])
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    return APIResponse(success=True, message="OK", data=service.get_candidate(db, candidate_id))


@router.put("/{candidate_id}", response_model=APIResponse[CandidateRead])
def update_candidate(candidate_id: int, payload: CandidateUpdate, db: Session = Depends(get_db)):
    candidate = service.update_candidate(db, candidate_id, payload)
    return APIResponse(success=True, message="Candidate updated.", data=candidate)
