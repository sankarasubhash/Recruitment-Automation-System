import json

from pydantic import BaseModel, model_validator

from app.services.question_generator import GeneratedQuestion
from app.services.structured_content import generate_structured_content


class GeminiQuestion(BaseModel):
    question_text: str
    expected_points: list[str]


class GeminiQuestionSet(BaseModel):
    questions: list[GeminiQuestion]

    @model_validator(mode="after")
    def validate_questions(self) -> "GeminiQuestionSet":
        if len(self.questions) != 10:
            raise ValueError("Gemini must return exactly 10 questions")
        if any(
            not question.question_text.strip()
            or not question.expected_points
            or any(not point.strip() for point in question.expected_points)
            for question in self.questions
        ):
            raise ValueError("Gemini questions and expected points must not be empty")
        return self


def generate_questions(
    job_description: str,
    candidate_skills: list[str],
) -> list[GeneratedQuestion]:
    prompt = (
        "Create exactly 10 job-relevant interview questions for a candidate. "
        "Vary the questions across experience, problem solving, collaboration, "
        "quality, communication, and role-specific skills. For each question, "
        "provide concise expected_points for internal evaluation. Avoid questions "
        "about protected personal characteristics. Return only the requested schema.\n\n"
        f"Job description:\n{job_description}\n\n"
        f"Candidate skills:\n{json.dumps(candidate_skills)}"
    )
    result = generate_structured_content(prompt, GeminiQuestionSet)
    return [
        GeneratedQuestion(
            question_number=number,
            question_text=question.question_text,
            expected_points=question.expected_points,
        )
        for number, question in enumerate(result.questions, start=1)
    ]
