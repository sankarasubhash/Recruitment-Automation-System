import json
from collections.abc import Sequence

from pydantic import BaseModel, Field, model_validator

from app.services.ai_service import AnswerForScoring
from app.services.structured_content import generate_structured_content


class GeminiAnswerScore(BaseModel):
    question_id: int = Field(ge=1)
    score: float = Field(ge=0, le=10)
    feedback: str

    @model_validator(mode="after")
    def validate_score_and_feedback(self) -> "GeminiAnswerScore":
        if not self.feedback.strip():
            raise ValueError("Gemini feedback must not be empty")
        return self


class GeminiInterviewScore(BaseModel):
    answers: list[GeminiAnswerScore]

    @model_validator(mode="after")
    def validate_answer_count_and_ids(self) -> "GeminiInterviewScore":
        question_ids = [answer.question_id for answer in self.answers]
        if len(question_ids) != 10 or len(set(question_ids)) != 10:
            raise ValueError("Gemini must return scores for 10 distinct questions")
        return self


def _validate_question_ids(
    result: GeminiInterviewScore,
    expected_ids: set[int],
) -> None:
    returned_ids = {answer.question_id for answer in result.answers}
    if returned_ids != expected_ids:
        raise ValueError("Gemini returned scores for unexpected question IDs")


def score_answers(
    answers: Sequence[AnswerForScoring],
) -> dict[int, tuple[float, str]]:
    if len(answers) != 10:
        raise ValueError("Exactly 10 answers are required for Gemini scoring")

    request_answers = [
        {
            "question_id": answer.question_id,
            "question": answer.question_text,
            "expected_points": list(answer.expected_points),
            "candidate_answer": answer.answer_text,
        }
        for answer in answers
    ]
    prompt = (
        "Score all 10 interview answers independently from 0 to 10 using this "
        "rubric: relevance to the question (0-3), specific example (0-2), clear "
        "actions and results (0-3), and sufficient detail (0-2). Empty, off-topic, "
        "or substantially repeated answers should receive low scores. Score only "
        "what each answer explicitly says; do not infer missing details. If an answer "
        "does not address the specific tool or situation asked about, its score must "
        "not exceed 5 out of 10. Do not infer or score protected personal "
        "characteristics. Feedback must cite only facts stated in the answer and "
        "must not invent or assume details. Give concise feedback with one useful "
        "improvement suggestion. Return exactly one score for each supplied "
        "question_id and no additional text.\n\n"
        f"Interview answers:\n{json.dumps(request_answers, ensure_ascii=True)}"
    )
    expected_ids = {answer.question_id for answer in answers}
    result = generate_structured_content(
        prompt,
        GeminiInterviewScore,
        lambda value: _validate_question_ids(value, expected_ids),
    )

    return {
        answer.question_id: (answer.score, answer.feedback)
        for answer in result.answers
    }
