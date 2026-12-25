"""Read the recruiter's queue. The projection is provisional until schema review."""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import DateTime, update, Column, Float, Integer, MetaData, String, Table, select
from sqlalchemy.orm import Session

from app.modules.notifications.service import record_outcome
from .evaluation import report_decision
from .schemas import ApprovalPage, PendingApproval, Decision, DecisionResult

# Independent metadata keeps this proposed table out of shared migrations.
queue = Table(
    "approval_queue", MetaData(),
    Column("approval_id", Integer, primary_key=True),
    Column("application_id", Integer, nullable=False),
    Column("recruiter_id", String, nullable=False),
    Column("candidate_email", String, nullable=False),
    Column("candidate_name", String, nullable=False),
    Column("job_title", String, nullable=False),
    Column("trace_id", String(64)),
    Column("interview_score", Float),
    Column("decision_reason", String(1000)),
    Column("decided_at", DateTime(timezone=True)),
    Column("decided_by", String),
    Column("classification", String),
    Column("status", String, nullable=False),
)


def list_pending(db: Session, recruiter_id: str, limit: int, offset: int) -> ApprovalPage:
    query = (
        select(queue)
        .where(queue.c.recruiter_id == recruiter_id, queue.c.status == "pending")
        .order_by(queue.c.approval_id)
        .offset(offset)
        .limit(limit + 1)
    )
    rows = db.execute(query).mappings().all()
    return ApprovalPage(
        items=[PendingApproval.model_validate(row) for row in rows[:limit]],
        limit=limit,
        offset=offset,
        has_more=len(rows) > limit,
    )


def decide(db: Session, recruiter_id: str, approval_id: int, body: Decision,
           evaluator=None) -> DecisionResult:
    owned = (queue.c.approval_id == approval_id) & (queue.c.recruiter_id == recruiter_id)
    status = "approved" if body.decision == "approve" else "rejected"
    classification = "selected" if status == "approved" else "rejected"
    now = datetime.now(timezone.utc)
    try:
        # Only one competing request can change a pending row.
        row = db.execute(
            update(queue).where(owned, queue.c.status == "pending")
            .values(status=status, decision_reason=body.reason, decided_by=recruiter_id,
                    decided_at=now, classification=classification)
            .returning(queue.c.application_id, queue.c.job_title,
                       queue.c.candidate_name, queue.c.candidate_email, queue.c.trace_id)
        ).first()
        if row is None:
            if db.scalar(select(queue.c.approval_id).where(owned)) is None:
                raise HTTPException(404, "Approval not found")
            raise HTTPException(409, "This approval has already been decided")
        record_outcome(db, recruiter_id, approval_id, row.application_id, row.job_title, status,
                       row.candidate_name, row.candidate_email)
        result = DecisionResult(
            approval_id=approval_id, application_id=row.application_id, status=status,
            classification=classification, decided_at=now, email_status="queued",
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    report_decision(evaluator, row.trace_id, status)
    return result
