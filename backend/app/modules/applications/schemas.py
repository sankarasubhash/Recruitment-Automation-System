"""Applications API schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.application import ApplicationStatus


class ApplicationCreate(BaseModel):
    candidate_id: int = Field(gt=0)
    job_id: int = Field(gt=0)
    # Optional: defaults to the candidate's most recent resume when omitted.
    resume_id: int | None = Field(default=None, gt=0)
    cover_letter: str | None = Field(default=None, max_length=5000)


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus

    @field_validator("status", mode="before")
    @classmethod
    def _case_insensitive(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: int = Field(validation_alias="id")
    candidate_id: int
    job_id: int
    resume_id: int | None = None
    cover_letter: str | None = None
    status: str
    created_at: datetime  # when the candidate applied
    updated_at: datetime
