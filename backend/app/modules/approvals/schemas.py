"""Response fields for the recruiter queue."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PendingApproval(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    approval_id: int
    application_id: int
    candidate_name: str
    job_title: str
    interview_score: float | None
    status: Literal["pending"]


class ApprovalPage(BaseModel):
    items: list[PendingApproval]
    limit: int
    offset: int
    has_more: bool


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: Literal["approve", "reject"]
    reason: str = Field(min_length=1, max_length=1000, examples=["Interview reviewed"])


class DecisionResult(BaseModel):
    approval_id: int
    application_id: int
    status: Literal["approved", "rejected"]
    classification: Literal["selected", "rejected"]
    decided_at: datetime
    email_status: Literal["queued"]
