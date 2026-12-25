"""Provisional inbox and email outbox. Delivery belongs to a separate worker."""

from email.utils import make_msgid

from fastapi import HTTPException
from sqlalchemy import Boolean, Column, Integer, MetaData, String, Table, select, update
from sqlalchemy.orm import Session

from .schemas import Notification

metadata = MetaData()
inbox = Table(
    "notifications", metadata,
    Column("notification_id", Integer, primary_key=True),
    Column("recipient_id", String, nullable=False),
    Column("application_id", Integer, nullable=False),
    Column("message", String, nullable=False),
    Column("is_read", Boolean, nullable=False, default=False),
)
outbox = Table(
    "decision_emails", metadata,
    Column("approval_id", Integer, primary_key=True),
    Column("application_id", Integer, nullable=False),
    Column("recipient", String, nullable=False),
    Column("message_id", String, nullable=False),
    Column("attempts", Integer, default=0, nullable=False),
    Column("next_attempt", Integer, default=0, nullable=False),
    Column("subject", String, nullable=False),
    Column("body", String, nullable=False),
    Column("status", String, nullable=False),
)


def record_outcome(db: Session, recruiter_id: str, approval_id: int,
                   application_id: int, job_title: str, status: str,
                   name: str, email: str) -> None:
    db.execute(inbox.insert().values(
        recipient_id=recruiter_id, application_id=application_id,
        message=f"Application {application_id} for {job_title}: {status}.",
    ))
    outcome = (
        "You have been selected for the next stage. We will email you the details soon."
        if status == "approved" else
        "We will not be moving forward with your application this time. "
        "We appreciate the time you spent interviewing with us."
    )
    db.execute(outbox.insert().values(
        approval_id=approval_id, application_id=application_id, status="queued",
        recipient=email, message_id=make_msgid(domain="recruitment.invalid"),
        subject="Your next interview stage" if status == "approved" else "Your application update",
        body=(f"Hello {name},\n\nThank you for applying for the {job_title} position."
              f"\n\n{outcome}\n\nBest wishes,\n\nRecruitment Team"),
    ))


def messages(db: Session, owner: str, limit: int, offset: int) -> list[Notification]:
    rows = db.execute(
        select(inbox).where(inbox.c.recipient_id == owner)
        .order_by(inbox.c.notification_id.desc()).limit(limit).offset(offset)
    ).mappings()
    return [Notification.model_validate(row) for row in rows]


def mark_read(db: Session, owner: str, notification_id: int) -> Notification:
    row = db.execute(
        update(inbox).where(inbox.c.recipient_id == owner,
                            inbox.c.notification_id == notification_id)
        .values(is_read=True).returning(*inbox.c)
    ).mappings().first()
    if row is None:
        db.rollback()
        raise HTTPException(404, "Notification not found")
    result = Notification.model_validate(row)
    db.commit()
    return result
