"""Job application logic."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.modules.applications.schemas import ApplicationCreate


def create_application(db: Session, payload: ApplicationCreate) -> Application:
    # TODO(jobs): verify payload.job_id exists once the Job model is merged.
    # TODO(auth): take candidate_id from the logged-in user instead of the body.
    candidate = db.get(Candidate, payload.candidate_id)
    if candidate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Candidate not found.")

    dup = db.scalar(
        select(Application.id).where(
            Application.candidate_id == payload.candidate_id,
            Application.job_id == payload.job_id,
        )
    )
    if dup is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Candidate has already applied for this job.")

    if payload.resume_id is not None:
        resume = db.get(Resume, payload.resume_id)
        if resume is None or resume.candidate_id != candidate.id:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Resume not found for this candidate."
            )
    else:
        resume = db.scalar(
            select(Resume)
            .where(Resume.candidate_id == candidate.id)
            .order_by(Resume.id.desc())
            .limit(1)
        )

    application = Application(
        candidate_id=candidate.id,
        job_id=payload.job_id,
        resume_id=resume.id if resume else None,
        cover_letter=payload.cover_letter,
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Candidate has already applied for this job.")
    db.refresh(application)
    return application


def get_application(db: Session, application_id: int) -> Application:
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")
    return application


def list_applications(
    db: Session,
    *,
    candidate_id: int | None = None,
    job_id: int | None = None,
    status_filter: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> list[Application]:
    stmt = select(Application).order_by(Application.id.desc())
    if candidate_id is not None:
        stmt = stmt.where(Application.candidate_id == candidate_id)
    if job_id is not None:
        stmt = stmt.where(Application.job_id == job_id)
    if status_filter is not None:
        stmt = stmt.where(Application.status == status_filter)
    return list(db.scalars(stmt.offset(skip).limit(limit)))


def update_status(db: Session, application_id: int, new_status: str) -> Application:
    application = get_application(db, application_id)
    application.status = new_status
    db.commit()
    db.refresh(application)
    return application
