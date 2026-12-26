from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import InterviewSlotStatus
from app.models import InterviewSlot
from app.schemas import (
    BookSlotRequest,
    InterviewSlotCreate,
    InterviewSlotRead,
    SlotResponseRequest,
)

router = APIRouter(prefix="/api/v1/interview-slots", tags=["interview slots"])


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _overlaps(
    start_time: datetime,
    end_time: datetime,
    other_start: datetime,
    other_end: datetime,
) -> bool:
    return start_time < other_end and end_time > other_start


def _check_no_overlap(
    db: Session,
    recruiter_id: int,
    start_time: datetime,
    end_time: datetime,
    exclude_slot_id: int | None = None,
) -> None:
    query = select(InterviewSlot).where(InterviewSlot.recruiter_id == recruiter_id)
    if exclude_slot_id is not None:
        query = query.where(InterviewSlot.id != exclude_slot_id)
    existing_slots = db.scalars(query).all()
    if any(
        _overlaps(start_time, end_time, slot.start_time, slot.end_time)
        for slot in existing_slots
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview slot overlaps another slot for this recruiter",
        )


@router.post(
    "",
    response_model=list[InterviewSlotRead],
    status_code=status.HTTP_201_CREATED,
)
def create_interview_slots(
    slots: list[InterviewSlotCreate],
    db: Session = Depends(get_db),
) -> list[InterviewSlot]:
    if not slots:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one slot is required",
        )

    now = _utc_now_naive()
    for slot in slots:
        if slot.start_time <= now:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Interview slots must be in the future",
            )

    submitted_slots: list[tuple[int, datetime, datetime]] = []
    for slot in slots:
        _check_no_overlap(db, slot.recruiter_id, slot.start_time, slot.end_time)
        if any(
            recruiter_id == slot.recruiter_id
            and _overlaps(slot.start_time, slot.end_time, start, end)
            for recruiter_id, start, end in submitted_slots
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Submitted slots overlap for the same recruiter",
            )
        submitted_slots.append((slot.recruiter_id, slot.start_time, slot.end_time))

    records = [
        InterviewSlot(
            recruiter_id=slot.recruiter_id,
            candidate_id=slot.candidate_id,
            job_id=slot.job_id,
            start_time=slot.start_time,
            end_time=slot.end_time,
            status=InterviewSlotStatus.AVAILABLE,
        )
        for slot in slots
    ]
    db.add_all(records)
    db.commit()
    for record in records:
        db.refresh(record)
    return records


@router.get("", response_model=list[InterviewSlotRead])
def list_available_interview_slots(
    db: Session = Depends(get_db),
) -> list[InterviewSlot]:
    return db.scalars(
        select(InterviewSlot)
        .where(
            InterviewSlot.status == InterviewSlotStatus.AVAILABLE,
            InterviewSlot.start_time > _utc_now_naive(),
        )
        .order_by(InterviewSlot.start_time)
    ).all()


@router.post(
    "/{slot_id}/book",
    response_model=InterviewSlotRead,
)
def book_interview_slot(
    slot_id: int,
    request: BookSlotRequest,
    db: Session = Depends(get_db),
) -> InterviewSlot:
    slot = db.get(InterviewSlot, slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")
    now = _utc_now_naive()
    if slot.status != InterviewSlotStatus.AVAILABLE or slot.start_time <= now:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is no longer available",
        )

    result = db.execute(
        update(InterviewSlot)
        .where(
            InterviewSlot.id == slot_id,
            InterviewSlot.status == InterviewSlotStatus.AVAILABLE,
            InterviewSlot.start_time > now,
        )
        .values(
            candidate_id=request.candidate_id,
            status=InterviewSlotStatus.BOOKED,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is no longer available",
        )
    db.commit()
    db.refresh(slot)
    return slot


@router.patch("/{slot_id}/response", response_model=InterviewSlotRead)
def respond_to_interview_slot(
    slot_id: int,
    request: SlotResponseRequest,
    db: Session = Depends(get_db),
) -> InterviewSlot:
    slot = db.get(InterviewSlot, slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")
    if slot.status not in (
        InterviewSlotStatus.BOOKED,
        InterviewSlotStatus.RESCHEDULE_REQUESTED,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A response is only allowed for a booked or reschedule-requested slot",
        )

    if request.action == "reschedule":
        assert request.new_start_time is not None and request.new_end_time is not None
        if request.new_start_time <= _utc_now_naive():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Rescheduled slots must be in the future",
            )
        _check_no_overlap(
            db,
            slot.recruiter_id,
            request.new_start_time,
            request.new_end_time,
            exclude_slot_id=slot.id,
        )
        slot.start_time = request.new_start_time
        slot.end_time = request.new_end_time
        slot.status = InterviewSlotStatus.RESCHEDULE_REQUESTED
    elif request.action == "accept":
        slot.status = InterviewSlotStatus.ACCEPTED
    else:
        slot.status = InterviewSlotStatus.REJECTED

    slot.response_note = request.note
    db.commit()
    db.refresh(slot)
    return slot
