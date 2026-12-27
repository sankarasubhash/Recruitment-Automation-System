import json

import httpx
import pytest

from app.services import ai_service, groq_client
from app.services.gemini_client import GeminiRequestError
from app.services.gemini_scoring import GeminiAnswerScore


def _response(
    payload: object,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers=headers,
        json={
            "choices": [
                {"message": {"content": json.dumps(payload)}},
            ]
        },
    )


def test_groq_generates_questions_and_scores_using_strict_structured_output(
    monkeypatch,
) -> None:
    responses = [
        _response(
            {
                "questions": [
                    {
                        "question_text": f"Question {number}",
                        "expected_points": ["Evidence"],
                    }
                    for number in range(1, 11)
                ]
            }
        ),
        _response(
            {
                "answers": [
                    {
                        "question_id": question_id,
                        "score": 8,
                        "feedback": "Relevant example; clarify the result.",
                    }
                    for question_id in range(21, 31)
                ]
            }
        ),
    ]
    requests: list[dict[str, object]] = []

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        assert url == groq_client.GROQ_CHAT_COMPLETIONS_URL
        requests.append(kwargs)
        return responses.pop(0)

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-logged")
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    questions = ai_service.generate_questions("Backend role", ["Python"])
    answers = [
        ai_service.AnswerForScoring(
            question_id=question_id,
            answer_text=f"Answer {question_id}",
            question_text=f"Question {question_id}",
            expected_points=["Evidence"],
        )
        for question_id in range(21, 31)
    ]
    scores = ai_service.score_answers(answers)

    assert len(questions) == 10
    assert set(scores) == set(range(21, 31))
    assert all(score == 8 for score, _ in scores.values())
    assert len(requests) == 2
    scoring_prompt = requests[1]["json"]["messages"][0]["content"]
    assert "Score only what each answer explicitly says" in scoring_prompt
    assert "must not exceed 5 out of 10" in scoring_prompt
    assert "must not invent or assume details" in scoring_prompt
    for request in requests:
        assert request["timeout"] == 60.0
        assert request["headers"] == {"Authorization": "Bearer test-key-not-logged"}
        payload = request["json"]
        assert payload["model"] == "openai/gpt-oss-120b"
        assert payload["reasoning_effort"] == "low"
        output_format = payload["response_format"]
        assert output_format["type"] == "json_schema"
        assert output_format["json_schema"]["strict"] is True

    question_schema = requests[0]["json"]["response_format"]["json_schema"]["schema"]
    score_schema = requests[1]["json"]["response_format"]["json_schema"]["schema"]
    assert question_schema["additionalProperties"] is False
    assert question_schema["required"] == ["questions"]
    assert score_schema["additionalProperties"] is False
    assert score_schema["required"] == ["answers"]
    for schema in (question_schema, score_schema):
        assert "minimum" not in json.dumps(schema)
        assert "maximum" not in json.dumps(schema)
        assert schema["$defs"]
        for definition in schema["$defs"].values():
            assert definition["additionalProperties"] is False
            assert set(definition["required"]) == set(definition["properties"])


def test_groq_does_not_retry_rate_limit_response(monkeypatch, caplog) -> None:
    calls = 0

    def fake_post(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _response({}, status_code=429)

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setenv("GROQ_API_KEY", "sensitive-key")

    with pytest.raises(GeminiRequestError):
        groq_client.generate_structured_content("private prompt", GeminiAnswerScore)

    assert calls == 1
    assert "status_code=429" in caplog.text
    assert "sensitive-key" not in caplog.text
    assert "private prompt" not in caplog.text


def test_groq_waits_and_retries_short_retry_after_once(monkeypatch, caplog) -> None:
    responses = [
        _response(
            {},
            status_code=429,
            headers={"Retry-After": "5"},
        ),
        _response({"question_id": 1, "score": 8, "feedback": "Clear example."}),
    ]
    calls = 0
    waits: list[float] = []

    def fake_post(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return responses.pop(0)

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setattr(groq_client, "sleep", waits.append)
    monkeypatch.setenv("GROQ_API_KEY", "sensitive-key")

    result = groq_client.generate_structured_content(
        "private prompt",
        GeminiAnswerScore,
    )

    assert result.score == 8
    assert calls == 2
    assert waits == [5.0]
    assert "status_code=429 retry_after=5" in caplog.text
    assert "sensitive-key" not in caplog.text
    assert "private prompt" not in caplog.text


def test_groq_does_not_retry_long_retry_after(monkeypatch) -> None:
    calls = 0
    waits: list[float] = []

    def fake_post(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _response(
            {},
            status_code=429,
            headers={"Retry-After": "21"},
        )

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setattr(groq_client, "sleep", waits.append)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with pytest.raises(groq_client.GroqRateLimitError) as error:
        groq_client.generate_structured_content(
            "score an answer",
            GeminiAnswerScore,
        )

    assert error.value.retry_after == "21"
    assert calls == 1
    assert waits == []


def test_groq_retries_invalid_output_and_validates_with_original_model(
    monkeypatch,
) -> None:
    responses = [
        _response({"question_id": 1, "score": 11, "feedback": "Too high"}),
        _response({"question_id": 1, "score": 8, "feedback": "Add the result."}),
    ]
    calls = 0

    def fake_post(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return responses.pop(0)

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    result = groq_client.generate_structured_content(
        "score an answer",
        GeminiAnswerScore,
    )

    assert result.score == 8
    assert calls == 2


def test_groq_result_validator_failure_is_retried(monkeypatch) -> None:
    responses = [
        _response({"question_id": 1, "score": 8, "feedback": "Useful"}),
        _response({"question_id": 2, "score": 8, "feedback": "Useful"}),
    ]
    calls = 0

    def fake_post(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return responses.pop(0)

    def validate_score(result: GeminiAnswerScore) -> None:
        if result.question_id != 2:
            raise ValueError("unexpected question")

    monkeypatch.setattr(groq_client.httpx, "post", fake_post)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    result = groq_client.generate_structured_content(
        "score an answer",
        GeminiAnswerScore,
        validate_score,
    )

    assert result.question_id == 2
    assert calls == 2
