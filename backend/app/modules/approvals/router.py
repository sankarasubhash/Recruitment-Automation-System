"""Recruiter approval endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from .schemas import ApprovalPage, Decision, DecisionResult
from .service import list_pending, decide

router = APIRouter()


def require_recruiter() -> str:
    """Replace with the shared verified recruiter identity when auth is available."""
    raise HTTPException(503, "Recruiter authentication is not connected yet.")


@router.get("", responses={503: {"description": "Recruiter authentication unavailable"}})
def pending_approvals(
    recruiter_id: str = Depends(require_recruiter),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ApprovalPage:
    """List pending applications assigned to the signed-in recruiter, by approval ID."""
    return list_pending(db, recruiter_id, limit, offset)


@router.post("/{approval_id}/decision", responses={
    404: {"description": "No matching approval assigned to you"},
    409: {"description": "Decision already recorded"},
    503: {"description": "Recruiter authentication unavailable"},
})
def submit_decision(
    request: Request,
    approval_id: int,
    body: Decision,
    recruiter_id: str = Depends(require_recruiter),
    db: Session = Depends(get_db),
) -> DecisionResult:
    """Save a final decision and queue a candidate email in the same transaction."""
    return decide(db, recruiter_id, approval_id, body,
                  evaluator=getattr(request.app.state, "approval_evaluator", None))
