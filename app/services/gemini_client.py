import logging
import os
from collections.abc import Callable
from functools import lru_cache
from time import perf_counter
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError


logger = logging.getLogger(__name__)
REQUEST_TIMEOUT_MS = 60_000
REQUEST_ATTEMPTS = 2
ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class GeminiRequestError(RuntimeError):
    """Raised when Gemini fails or returns invalid structured output."""


@lru_cache(maxsize=1)
def get_gemini_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required when AI_PROVIDER=gemini")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=REQUEST_TIMEOUT_MS,
            retry_options=types.HttpRetryOptions(attempts=REQUEST_ATTEMPTS),
        ),
    )


def generate_structured_content(
    prompt: str,
    response_schema: type[ResponseModel],
    result_validator: Callable[[ResponseModel], None] | None = None,
) -> ResponseModel:
    started_at = perf_counter()
    try:
        response = get_gemini_client().models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=response_schema.model_json_schema(),
                thinking_config=types.ThinkingConfig(
                    thinking_level=types.ThinkingLevel.LOW,
                ),
            ),
        )
        if response.parsed is None:
            raise ValueError("Gemini returned no structured response")
        result = response_schema.model_validate(response.parsed)
        if result_validator is not None:
            result_validator(result)
    except Exception as error:
        duration_ms = round((perf_counter() - started_at) * 1000)
        if isinstance(error, ValidationError):
            errors = error.errors(
                include_input=False,
                include_context=False,
                include_url=False,
            )
            fields = ",".join(
                ".".join(str(part) for part in item["loc"])
                for item in errors
            )
            logger.warning(
                "duration_ms=%d error_type=%s field=%s",
                duration_ms,
                type(error).__name__,
                fields or "<unknown>",
            )
        else:
            logger.warning(
                "duration_ms=%d error_type=%s",
                duration_ms,
                type(error).__name__,
            )
        raise GeminiRequestError(
            "Gemini request failed; please retry."
        ) from None

    duration_ms = round((perf_counter() - started_at) * 1000)
    logger.info("duration_ms=%d error_type=none", duration_ms)
    return result
