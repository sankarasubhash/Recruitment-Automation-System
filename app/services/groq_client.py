import json
import logging
import os
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import perf_counter, sleep
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.services.gemini_client import GeminiRequestError

logger = logging.getLogger(__name__)
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
REQUEST_TIMEOUT_SECONDS = 60.0
REQUEST_ATTEMPTS = 2
DEFAULT_MODEL = "openai/gpt-oss-120b"
ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class GroqRateLimitError(GeminiRequestError):
    def __init__(self, retry_after: str | None) -> None:
        super().__init__("Groq rate limit reached; please retry later.")
        self.retry_after = retry_after


def _retry_after_seconds(retry_after: str | None) -> float | None:
    if retry_after is None:
        return None
    try:
        seconds = float(retry_after)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(retry_after)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
    return seconds if seconds >= 0 else None


def _strict_json_schema(response_schema: type[BaseModel]) -> dict[str, object]:
    schema = response_schema.model_json_schema()

    def update(value: object) -> None:
        if isinstance(value, dict):
            properties = value.get("properties")
            if value.get("type") == "object" or isinstance(properties, dict):
                value["additionalProperties"] = False
                value["required"] = (
                    list(properties) if isinstance(properties, dict) else []
                )
            value.pop("minimum", None)
            value.pop("maximum", None)
            for nested in value.values():
                update(nested)
        elif isinstance(value, list):
            for nested in value:
                update(nested)

    update(schema)
    return schema


def _parse_response(
    response: httpx.Response,
    response_schema: type[ResponseModel],
) -> ResponseModel:
    body = response.json()
    content = body["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("Groq returned invalid structured content")
    return response_schema.model_validate(json.loads(content))


def generate_structured_content(
    prompt: str,
    response_schema: type[ResponseModel],
    result_validator: Callable[[ResponseModel], None] | None = None,
) -> ResponseModel:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is required when AI_PROVIDER=groq")

    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    started_at = perf_counter()
    for attempt in range(REQUEST_ATTEMPTS):
        try:
            response = httpx.post(
                GROQ_CHAT_COMPLETIONS_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "reasoning_effort": "low",
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": response_schema.__name__,
                            "strict": True,
                            "schema": _strict_json_schema(response_schema),
                        },
                    },
                },
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except httpx.RequestError as error:
            logger.warning("error_type=%s", type(error).__name__)
            if attempt + 1 == REQUEST_ATTEMPTS:
                raise GeminiRequestError(
                    "Groq request failed; please retry."
                ) from None
            continue

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            logger.warning(
                "status_code=%d retry_after=%s",
                response.status_code,
                retry_after if retry_after is not None else "<missing>",
            )
            retry_after_seconds = _retry_after_seconds(retry_after)
            if (
                retry_after_seconds is not None
                and retry_after_seconds <= 20
                and attempt + 1 < REQUEST_ATTEMPTS
            ):
                sleep(retry_after_seconds)
                continue
            raise GroqRateLimitError(retry_after) from None

        if not 200 <= response.status_code < 300:
            logger.warning("status_code=%d", response.status_code)
            if response.status_code >= 500 and attempt + 1 < REQUEST_ATTEMPTS:
                continue
            raise GeminiRequestError(
                "Groq request failed; please retry."
            ) from None

        try:
            result = _parse_response(response, response_schema)
            if result_validator is not None:
                result_validator(result)
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            logger.warning("error_type=%s", type(error).__name__)
            if attempt + 1 == REQUEST_ATTEMPTS:
                raise GeminiRequestError(
                    "Groq request failed; please retry."
                ) from None
            continue

        duration_ms = round((perf_counter() - started_at) * 1000)
        logger.info("duration_ms=%d error_type=none", duration_ms)
        return result

    raise GeminiRequestError("Groq request failed; please retry.")
