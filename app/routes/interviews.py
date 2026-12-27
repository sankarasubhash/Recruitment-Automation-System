import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import InterviewSlotStatus, InterviewStatus
from app.models import Interview, InterviewAnswer, InterviewQuestion, InterviewSlot
from app.schemas import (
    InterviewGenerateRequest,
    InterviewGenerateResponse,
    InterviewQuestionResponse,
    InterviewQuestionsResponse,
    InterviewStartedResponse,
    ScoreInterviewResponse,
    ScoredAnswerResponse,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
)
from app.services.ai_service import (
    AnswerForScoring,
    generate_questions,
    get_ai_provider,
    score_answers,
)
from app.services.gemini_client import GeminiRequestError
from app.services.groq_client import GroqRateLimitError

router = APIRouter(prefix="/api/v1/interviews", tags=["interviews"])


@router.post(
    "/generate-questions",
    response_model=InterviewGenerateResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_interview_questions(
    request: InterviewGenerateRequest,
    db: Session = Depends(get_db),
) -> InterviewGenerateResponse:
    slot = db.get(InterviewSlot, request.slot_id)
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Slot not found")
    if slot.status != InterviewSlotStatus.ACCEPTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Questions can only be generated for an accepted slot",
        )
    if slot.candidate_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Accepted slot has no candidate",
        )
    existing_interview = db.scalar(
        select(Interview).where(Interview.slot_id == slot.id)
    )
    if existing_interview is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An interview already exists for this slot",
        )

    try:
        drafts = generate_questions(request.job_description, request.candidate_skills)
    except GroqRateLimitError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI limit reached; please retry later.",
            headers=(
                {"Retry-After": error.retry_after}
                if error.retry_after is not None
                else None
            ),
        ) from None
    except GeminiRequestError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Question generation is temporarily unavailable; please try again.",
        ) from None
    if len(drafts) != 10:
        raise RuntimeError("Question generator must return exactly 10 questions")

    interview = Interview(
        slot_id=slot.id,
        candidate_id=slot.candidate_id,
        job_id=slot.job_id,
        status=InterviewStatus.CREATED,
    )
    db.add(interview)
    try:
        db.flush()
        questions = [
            InterviewQuestion(
                interview_id=interview.id,
                question_number=draft.question_number,
                question_text=draft.question_text,
                expected_points=json.dumps(draft.expected_points),
            )
            for draft in drafts
        ]
        db.add_all(questions)
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(Interview).where(Interview.slot_id == slot.id)) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An interview already exists for this slot",
            )
        raise

    for question in questions:
        db.refresh(question)
    return InterviewGenerateResponse(
        interview_id=interview.id,
        status=interview.status,
        questions=[
            InterviewQuestionResponse.model_validate(question)
            for question in questions
        ],
    )


@router.get(
    "/{interview_id}/questions",
    response_model=InterviewQuestionsResponse,
)
def get_interview_questions(
    interview_id: int,
    db: Session = Depends(get_db),
) -> InterviewQuestionsResponse:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    questions = db.scalars(
        select(InterviewQuestion)
        .where(InterviewQuestion.interview_id == interview_id)
        .order_by(InterviewQuestion.question_number)
    ).all()
    return InterviewQuestionsResponse(
        interview_id=interview_id,
        questions=[
            InterviewQuestionResponse.model_validate(question)
            for question in questions
        ],
    )


@router.post(
    "/{interview_id}/start",
    response_model=InterviewStartedResponse,
)
def start_interview(
    interview_id: int,
    db: Session = Depends(get_db),
) -> InterviewStartedResponse:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    if interview.status != InterviewStatus.CREATED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a created interview can be started",
        )

    interview.status = InterviewStatus.IN_PROGRESS
    interview.started_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(interview)
    return InterviewStartedResponse(
        interview_id=interview.id,
        status=interview.status,
        started_at=interview.started_at,
    )


@router.post(
    "/{interview_id}/answers",
    response_model=SubmitAnswersResponse,
)
def submit_interview_answers(
    interview_id: int,
    request: SubmitAnswersRequest,
    db: Session = Depends(get_db),
) -> SubmitAnswersResponse:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    if interview.status != InterviewStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Answers can only be submitted for an in-progress interview",
        )

    questions = db.scalars(
        select(InterviewQuestion).where(
            InterviewQuestion.interview_id == interview_id
        )
    ).all()
    expected_question_ids = {question.id for question in questions}
    submitted_question_ids = {answer.question_id for answer in request.answers}
    if len(expected_question_ids) != 10:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview does not have exactly 10 questions",
        )
    if submitted_question_ids - expected_question_ids:
        existing_ids = set(
            db.scalars(
                select(InterviewQuestion.id).where(
                    InterviewQuestion.id.in_(submitted_question_ids)
                )
            ).all()
        )
        if submitted_question_ids - existing_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more question IDs were not found",
            )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Answers must reference questions from this interview",
        )
    if submitted_question_ids != expected_question_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An answer is required for every interview question",
        )

    db.add_all(
        InterviewAnswer(
            interview_id=interview_id,
            question_id=answer.question_id,
            answer_text=answer.answer_text,
        )
        for answer in request.answers
    )
    interview.status = InterviewStatus.SUBMITTED
    db.commit()
    return SubmitAnswersResponse(
        interview_id=interview_id,
        status=interview.status,
        submitted_answers=len(request.answers),
    )


@router.post(
    "/{interview_id}/score",
    response_model=ScoreInterviewResponse,
)
def score_interview(
    interview_id: int,
    db: Session = Depends(get_db),
) -> ScoreInterviewResponse:
    interview = db.get(Interview, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found",
        )
    if interview.status != InterviewStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a submitted interview can be scored",
        )

    answers = db.scalars(
        select(InterviewAnswer)
        .where(InterviewAnswer.interview_id == interview_id)
        .order_by(InterviewAnswer.question_id)
    ).all()
    if len(answers) != 10:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview must have exactly 10 submitted answers to be scored",
        )

    questions = db.scalars(
        select(InterviewQuestion).where(
            InterviewQuestion.interview_id == interview_id
        )
    ).all()
    questions_by_id = {question.id: question for question in questions}
    scoring_inputs: list[AnswerForScoring] = []
    for answer in answers:
        question = questions_by_id[answer.question_id]
        scoring_inputs.append(
            AnswerForScoring(
                question_id=answer.question_id,
                answer_text=answer.answer_text,
                question_text=question.question_text,
                expected_points=json.loads(question.expected_points),
            )
        )

    try:
        scores_by_question_id = score_answers(scoring_inputs)
    except GroqRateLimitError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI limit reached; please retry later.",
            headers=(
                {"Retry-After": error.retry_after}
                if error.retry_after is not None
                else None
            ),
        ) from None
    except GeminiRequestError:
        db.rollback()
        detail = (
            "Groq scoring is temporarily unavailable; no scores were saved. "
            "Retry scoring later."
            if get_ai_provider() == "groq"
            else (
                "Gemini scoring is temporarily unavailable; no scores were saved. "
                "Retry scoring later."
            )
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
        ) from None

    scored_answers: list[ScoredAnswerResponse] = []
    total_score = 0.0
    for answer in answers:
        answer.score, answer.feedback = scores_by_question_id[answer.question_id]
        total_score += answer.score
        scored_answers.append(
            ScoredAnswerResponse(
                question_id=answer.question_id,
                score=answer.score,
                feedback=answer.feedback,
            )
        )

    interview.total_score = total_score
    interview.status = InterviewStatus.SCORED
    db.commit()
    return ScoreInterviewResponse(
        interview_id=interview_id,
        status=interview.status,
        total_score=total_score,
        answers=scored_answers,
    )
