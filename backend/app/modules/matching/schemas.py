"""Response schemas for candidate matching."""

from pydantic import BaseModel


class MatchExperience(BaseModel):
    candidate_years: int | float
    required_years: int | float


class MatchData(BaseModel):
    extracted_skills: list[str]
    required_skills: list[str]
    matched_skills: list[str]
    missing_skills: list[str]
    experience: MatchExperience
    match_percentage: int
    ai_analysis: str
