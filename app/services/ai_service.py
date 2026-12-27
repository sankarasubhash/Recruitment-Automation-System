import os
from collections.abc import Sequence
from dataclasses import dataclass

from app.services.question_generator import GeneratedQuestion


@dataclass(frozen=True)
class AnswerForScoring:
    question_id: int
    answer_text: str
    question_text: str
    expected_points: Sequence[str]


def get_ai_provider() -> str:
    provider = os.getenv("AI_PROVIDER", "mock").strip().lower()
    if provider not in {"mock", "gemini", "groq"}:
        raise RuntimeError("AI_PROVIDER must be 'mock', 'gemini' or 'groq'")
    return provider


def generate_questions(
    job_description: str,
    candidate_skills: list[str],
) -> list[GeneratedQuestion]:
    if get_ai_provider() == "mock":
        from app.services.question_generator import generate_questions as mock_generate

        return mock_generate(job_description, candidate_skills)

    from app.services.gemini_question_generator import (
        generate_questions as gemini_generate,
    )

    return gemini_generate(job_description, candidate_skills)


def score_answers(
    answers: Sequence[AnswerForScoring],
) -> dict[int, tuple[float, str]]:
    if get_ai_provider() == "mock":
        from app.services.mock_scoring import score_answer as mock_score

        previous_answers: list[str] = []
        results: dict[int, tuple[float, str]] = {}
        for answer in answers:
            results[answer.question_id] = mock_score(
                answer.answer_text,
                answer.question_text,
                answer.expected_points,
                previous_answers,
            )
            previous_answers.append(answer.answer_text)
        return results

    from app.services.gemini_scoring import score_answers as gemini_score

    return gemini_score(answers)
