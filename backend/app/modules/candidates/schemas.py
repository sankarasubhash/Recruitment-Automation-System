"""Candidates API schemas."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.resumes.schemas import ResumeRead

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[\d\s().-]{7,20}$")


def _normalize_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("Enter a valid email address.")
    return value


def _normalize_phone(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if not _PHONE_RE.match(value):
        raise ValueError("Enter a valid phone number.")
    return value


def _normalize_skills(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in values:
        item = item.strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            cleaned.append(item[:60])
    return cleaned[:50]


class CandidateCreate(BaseModel):
    """Candidate self-registration / profile creation."""

    full_name: str = Field(min_length=2, max_length=255)
    email: str = Field(max_length=320)
    phone: str | None = Field(default=None, max_length=32)
    location: str | None = Field(default=None, max_length=255)
    current_title: str | None = Field(default=None, max_length=255)
    total_experience_years: float | None = Field(default=None, ge=0, le=60)
    skills: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return _normalize_phone(value)

    @field_validator("skills")
    @classmethod
    def _skills(cls, value: list[str]) -> list[str]:
        return _normalize_skills(value)


class CandidateUpdate(BaseModel):
    """Partial update (PATCH). Only fields that are sent are changed."""

    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=32)
    location: str | None = Field(default=None, max_length=255)
    current_title: str | None = Field(default=None, max_length=255)
    total_experience_years: float | None = Field(default=None, ge=0, le=60)
    skills: list[str] | None = Field(default=None, max_length=100)

    @field_validator("full_name", "email")
    @classmethod
    def _required_when_present(cls, value: str | None, info) -> str:
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null.")
        return value.strip()

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return _normalize_phone(value)

    @field_validator("skills")
    @classmethod
    def _skills(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _normalize_skills(value)


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    candidate_id: int = Field(validation_alias="id")
    full_name: str
    email: str
    phone: str | None = None
    location: str | None = None
    current_title: str | None = None
    total_experience_years: float | None = None
    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CandidateDetail(CandidateRead):
    """Candidate profile including uploaded resumes (newest first)."""

    resumes: list[ResumeRead] = Field(default_factory=list)
