import os
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


def generate_structured_content(
    prompt: str,
    response_schema: type[ResponseModel],
    result_validator: Callable[[ResponseModel], None] | None = None,
) -> ResponseModel:
    if os.getenv("AI_PROVIDER", "mock").strip().lower() == "groq":
        from app.services.groq_client import generate_structured_content as generate
    else:
        from app.services.gemini_client import (
            generate_structured_content as generate,
        )

    return generate(prompt, response_schema, result_validator)
