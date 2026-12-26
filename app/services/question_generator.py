from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratedQuestion:
    question_number: int
    question_text: str
    expected_points: list[str]


def generate_questions(
    job_description: str,
    candidate_skills: list[str],
) -> list[GeneratedQuestion]:
    """Return deterministic mock questions; replace this function with an AI provider later."""
    role_focus = " ".join(job_description.split())[:240]
    skill_focus = ", ".join(skill.strip() for skill in candidate_skills if skill.strip())
    if not skill_focus:
        skill_focus = "the skills relevant to the role"

    prompts = [
        (
            "Which responsibility in this job description best matches your experience?",
            [f"Connects experience to the role: {role_focus}", "Provides a specific example and outcome"],
        ),
        (
            f"Describe a project where you applied {skill_focus}. What was your contribution?",
            [f"Explains practical use of: {skill_focus}", "Describes contribution and outcome"],
        ),
        (
            "Tell us about a challenging problem you solved while working with others.",
            ["Explains the challenge and actions taken", "Describes collaboration and the result"],
        ),
        (
            "How do you prioritize when several important tasks have competing deadlines?",
            ["Explains a prioritization method", "Gives a relevant example"],
        ),
        (
            "Describe a time you received critical feedback. How did you respond?",
            ["Shows openness to feedback", "Explains a concrete improvement"],
        ),
        (
            "How would you approach your first project in this role?",
            ["Clarifies goals and constraints", "Outlines practical steps and communication"],
        ),
        (
            "Tell us about a mistake you made at work and what you learned from it.",
            ["Takes responsibility", "Explains learning and changed behavior"],
        ),
        (
            "How do you make sure your work meets quality expectations?",
            ["Describes a quality-checking process", "Provides a concrete example"],
        ),
        (
            "Describe how you would explain a complex work issue to a non-specialist.",
            ["Adapts communication to the audience", "Checks understanding"],
        ),
        (
            "What would you like to learn or accomplish in this position over the next year?",
            ["Sets role-relevant goals", "Connects goals to the job description"],
        ),
    ]
    return [
        GeneratedQuestion(
            question_number=number,
            question_text=question,
            expected_points=points,
        )
        for number, (question, points) in enumerate(prompts, start=1)
    ]
