"""Application endpoints: apply for a job, list, update status."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.models.application import ApplicationStatus
from app.modules.applications import service
from app.modules.applications.schemas import (
    ApplicationCreate,
    ApplicationRead,
    ApplicationStatusUpdate,
)
from app.schemas.common import APIResponse

router = APIRouter()


@router.post("", response_model=APIResponse[ApplicationRead], status_code=status.HTTP_201_CREATED)
def apply_for_job(payload: ApplicationCreate, db: Session = Depends(get_db)):
    application = service.create_application(db, payload)
    return APIResponse(success=True, message="Application submitted.", data=application)


@router.get("", response_model=APIResponse[list[ApplicationRead]])
def list_applications(
    candidate_id: int | None = Query(None, gt=0),
    job_id: int | None = Query(None, gt=0),
    status_filter: str | None = Query(None, alias="status", max_length=30),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    status_value = None
    if status_filter:
        try:
            status_value = ApplicationStatus(status_filter.strip().upper()).value
        except ValueError:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "status must be one of: " + ", ".join(s.value for s in ApplicationStatus),
            )
    items = service.list_applications(
        db,
        candidate_id=candidate_id,
        job_id=job_id,
        status_filter=status_value,
        skip=skip,
        limit=limit,
    )
    return APIResponse(success=True, message="OK", data=items)


@router.get("/{application_id}", response_model=APIResponse[ApplicationRead])
def get_application(application_id: int, db: Session = Depends(get_db)):
    return APIResponse(success=True, message="OK", data=service.get_application(db, application_id))


@router.patch("/{application_id}/status", response_model=APIResponse[ApplicationRead])
def update_application_status(
    application_id: int, payload: ApplicationStatusUpdate, db: Session = Depends(get_db)
):
    # TODO(auth): restrict to HR/admin roles.
    application = service.update_status(db, application_id, payload.status.value)
    return APIResponse(success=True, message="Status updated.", data=application)
