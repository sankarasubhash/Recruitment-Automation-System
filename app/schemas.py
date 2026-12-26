from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator

from app.enums import InterviewSlotStatus, InterviewStatus


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


class InterviewSlotCreate(BaseModel):
    recruiter_id: int = Field(gt=0)
    candidate_id: int | None = Field(default=None, gt=0)
    job_id: int = Field(gt=0)
    start_time: datetime
    end_time: datetime

    @field_validator("start_time", "end_time")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        return _utc_naive(value)

    @model_validator(mode="after")
    def end_after_start(self) -> "InterviewSlotCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class InterviewSlotRead(BaseModel):
    id: int
    recruiter_id: int
    candidate_id: int | None
    job_id: int
    start_time: datetime
    end_time: datetime
    status: InterviewSlotStatus
    response_note: str | None

    model_config = ConfigDict(from_attributes=True)


class BookSlotRequest(BaseModel):
    candidate_id: int = Field(gt=0)


class SlotResponseRequest(BaseModel):
    action: Literal["accept", "reschedule", "reject"]
    note: str | None = None
    new_start_time: datetime | None = None
    new_end_time: datetime | None = None

    @field_validator("new_start_time", "new_end_time")
    @classmethod
    def normalize_time(cls, value: datetime | None) -> datetime | None:
        return _utc_naive(value) if value is not None else None

    @model_validator(mode="after")
    def validate_reschedule_times(self) -> "SlotResponseRequest":
        has_new_start = self.new_start_time is not None
        has_new_end = self.new_end_time is not None
        if self.action == "reschedule":
            if not has_new_start or not has_new_end:
                raise ValueError("reschedule requires new_start_time and new_end_time")
            if self.new_end_time <= self.new_start_time:
                raise ValueError("new_end_time must be after new_start_time")
        elif has_new_start or has_new_end:
            raise ValueError("new times are only allowed for a reschedule")
        return self


class InterviewGenerateRequest(BaseModel):
    slot_id: int = Field(gt=0)
    job_description: str = Field(min_length=1)
    candidate_skills: list[str]


class InterviewQuestionResponse(BaseModel):
    id: int
    question_number: int
    question_text: str

    model_config = ConfigDict(from_attributes=True)


class InterviewGenerateResponse(BaseModel):
    interview_id: int
    status: InterviewStatus
    questions: list[InterviewQuestionResponse]


class InterviewQuestionsResponse(BaseModel):
    interview_id: int
    questions: list[InterviewQuestionResponse]


class InterviewStartedResponse(BaseModel):
    interview_id: int
    status: InterviewStatus
    started_at: datetime


class AnswerSubmission(BaseModel):
    question_id: int = Field(gt=0)
    answer_text: str


class SubmitAnswersRequest(BaseModel):
    answers: list[AnswerSubmission] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def answer_question_ids_are_unique(self) -> "SubmitAnswersRequest":
        question_ids = [answer.question_id for answer in self.answers]
        if len(set(question_ids)) != len(question_ids):
            raise ValueError("each question can only be answered once")
        return self


class SubmitAnswersResponse(BaseModel):
    interview_id: int
    status: InterviewStatus
    submitted_answers: int


class ScoredAnswerResponse(BaseModel):
    question_id: int
    score: float
    feedback: str


class ScoreInterviewResponse(BaseModel):
    interview_id: int
    status: InterviewStatus
    total_score: float
    answers: list[ScoredAnswerResponse]
