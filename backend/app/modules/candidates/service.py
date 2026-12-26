"""Candidate business logic."""

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.modules.candidates.schemas import CandidateCreate, CandidateUpdate


def _email_taken(db: Session, email: str, exclude_id: int | None = None) -> bool:
    stmt = select(Candidate.id).where(Candidate.email == email)
    if exclude_id is not None:
        stmt = stmt.where(Candidate.id != exclude_id)
    return db.scalar(stmt) is not None


def _conflict() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "A candidate with this email already exists.")


def create_candidate(db: Session, payload: CandidateCreate) -> Candidate:
    if _email_taken(db, payload.email):
        raise _conflict()
    candidate = Candidate(**payload.model_dump())
    db.add(candidate)
    try:
        db.commit()
    except IntegrityError:  # race: two requests with the same email
        db.rollback()
        raise _conflict()
    db.refresh(candidate)
    return candidate


def get_candidate(db: Session, candidate_id: int) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidate not found.")
    return candidate


def list_candidates(
    db: Session, *, skip: int = 0, limit: int = 20, q: str | None = None
) -> list[Candidate]:
    stmt = select(Candidate).order_by(Candidate.id.desc())
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(Candidate.full_name).like(like), Candidate.email.like(like))
        )
    return list(db.scalars(stmt.offset(skip).limit(limit)))


def update_candidate(db: Session, candidate_id: int, payload: CandidateUpdate) -> Candidate:
    candidate = get_candidate(db, candidate_id)
    changes = payload.model_dump(exclude_unset=True)
    new_email = changes.get("email")
    if new_email and _email_taken(db, new_email, exclude_id=candidate.id):
        raise _conflict()
    for field, value in changes.items():
        setattr(candidate, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict()
    db.refresh(candidate)
    return candidate
