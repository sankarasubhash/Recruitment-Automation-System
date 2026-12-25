from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.approvals.router import require_recruiter
from .schemas import Notification
from .service import mark_read, messages

router = APIRouter()


@router.get("")
def list_notifications(
    owner: str = Depends(require_recruiter),
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[Notification]:
    """Show your most recent notifications first."""
    return messages(db, owner, limit, offset)


@router.patch("/{notification_id}/read", responses={404: {"description": "Not found"}})
def read_notification(
    notification_id: int,
    owner: str = Depends(require_recruiter),
    db: Session = Depends(get_db),
) -> Notification:
    """Mark your notification as read. Repeating this is safe."""
    return mark_read(db, owner, notification_id)
