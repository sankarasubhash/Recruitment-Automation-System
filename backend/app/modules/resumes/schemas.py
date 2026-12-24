"""Resumes API schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResumeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    resume_id: int = Field(validation_alias="id")
    candidate_id: int
    original_filename: str
    content_type: str
    file_size: int
    storage_path: str
    parse_status: str
    parse_error: str | None = None
    parsed_data: dict[str, Any] | None = None
    created_at: datetime


class ResumeDetail(ResumeRead):
    """Single-resume view that also returns the extracted text."""

    raw_text: str | None = None
