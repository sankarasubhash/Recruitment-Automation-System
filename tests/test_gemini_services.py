import json
from types import SimpleNamespace

import httpx2
import pytest
from google import genai
from google.genai import types as genai_types
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.services import ai_service, gemini_client
from app.services.gemini_question_generator import GeminiQuestionSet
from app.services.gemini_scoring import GeminiAnswerScore, GeminiInterviewScore
from app.main import app


class FakeModels:
    def __init__(self, parsed: object) -> None:
        self.parsed = parsed
        self.request: dict[str, object] | None = None
        self.calls = 0

    def generate_content(self, **request: object) -> SimpleNamespace:
        self.calls += 1
        self.request = request
        return SimpleNamespace(parsed=self.parsed)


def _install_fake_client(monkeypatch, parsed: object) -> FakeModels:
    models = FakeModels(parsed)
    monkeypatch.setattr(
        gemini_client,
        "get_gemini_client",
        lambda: SimpleNamespace(models=models),
    )
    return models


def test_gemini_question_generator_requests_ten_structured_questions(
    monkeypatch,
) -> None:
    generated = {
        "questions": [
            {"question_text": f"Question {number}", "expected_points": ["Evidence"]}
            for number in range(1, 11)
        ]
    }
    fake_models = _install_fake_client(monkeypatch, generated)
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    questions = ai_service.generate_questions("Backend role", ["Python"])

    assert len(questions) == 10
    assert [question.question_number for question in questions] == list(range(1, 11))
    assert questions[0].question_text == "Question 1"
    assert fake_models.request is not None
    assert fake_models.request["model"] == "gemini-3.8-flash"
    assert "Backend role" in fake_models.request["contents"]
    config = fake_models.request["config"]
    assert config.response_mime_type == "application/json"
    config_json = config.to_json_dict()
    assert config_json["response_schema"] == GeminiQuestionSet.model_json_schema()


def test_gemini_scoring_batches_ten_answers_into_one_validated_request(
    monkeypatch,
) -> None:
    question_ids = list(range(21, 31))
    fake_models = _install_fake_client(
        monkeypatch,
        {
            "answers": [
                {
                    "question_id": question_id,
                    "score": 8,
                    "feedback": "Relevant example; add a clearer result.",
                }
                for question_id in question_ids
            ]
        },
    )
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    answers = [
        ai_service.AnswerForScoring(
            question_id=question_id,
            answer_text=f"Answer {question_id}",
            question_text=f"Question {question_id}",
            expected_points=["Specific example", "Outcome"],
        )
        for question_id in question_ids
    ]
    scores = ai_service.score_answers(answers)

    assert set(scores) == set(question_ids)
    assert all(score == 8 for score, _ in scores.values())
    assert all("clearer result" in feedback for _, feedback in scores.values())
    assert fake_models.calls == 1
    assert fake_models.request is not None
    assert "Question 21" in fake_models.request["contents"]
    assert "Answer 30" in fake_models.request["contents"]
    config = fake_models.request["config"]
    assert (
        config.to_json_dict()["response_schema"]
        == GeminiInterviewScore.model_json_schema()
    )
    assert config.thinking_config.thinking_level.value == "LOW"
    assert config.to_json_dict()["thinking_config"]["thinking_level"] == "LOW"


def test_real_sdk_serializes_scoring_and_question_schemas_with_fake_network(
    monkeypatch,
) -> None:
    response_payloads = [
        {
            "questions": [
                {
                    "question_text": f"Question {number}",
                    "expected_points": ["Evidence"],
                }
                for number in range(1, 11)
            ]
        },
        {
            "answers": [
                {
                    "question_id": question_id,
                    "score": 7,
                    "feedback": "Relevant example; clarify the result.",
                }
                for question_id in range(21, 31)
            ]
        },
    ]
    network_calls = 0

    def fake_network(request):
        nonlocal network_calls
        payload = response_payloads[network_calls]
        network_calls += 1
        return httpx2.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [{"text": json.dumps(payload)}],
                        },
                        "finishReason": "STOP",
                    }
                ]
            },
        )

    transport_client = httpx2.Client(
        transport=httpx2.MockTransport(fake_network)
    )
    sdk_client = genai.Client(
        api_key="dummy-not-a-real-key",
        http_options=genai_types.HttpOptions(
            timeout=60_000,
            retry_options=genai_types.HttpRetryOptions(attempts=2),
            httpx_client=transport_client,
        ),
    )
    monkeypatch.setattr(gemini_client, "get_gemini_client", lambda: sdk_client)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    try:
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
    finally:
        sdk_client.close()

    assert len(questions) == 10
    assert set(scores) == set(range(21, 31))
    assert all(score == 7 for score, _ in scores.values())
    assert network_calls == 2


def test_gemini_client_uses_one_retry_and_sixty_second_timeout(monkeypatch) -> None:
    client_options: dict[str, object] = {}
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-logged")
    gemini_client.get_gemini_client.cache_clear()
    monkeypatch.setattr(
        gemini_client.genai,
        "Client",
        lambda **kwargs: client_options.update(kwargs) or SimpleNamespace(),
    )

    try:
        gemini_client.get_gemini_client()
    finally:
        gemini_client.get_gemini_client.cache_clear()

    http_options = client_options["http_options"]
    assert http_options.timeout == 60_000
    assert http_options.retry_options.attempts == 2


def test_gemini_scoring_rejects_question_ids_not_in_the_batch(monkeypatch) -> None:
    fake_models = _install_fake_client(
        monkeypatch,
        {
            "answers": [
                {"question_id": question_id, "score": 7, "feedback": "Good detail."}
                for question_id in range(1, 11)
            ]
        },
    )
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    answers = [
        ai_service.AnswerForScoring(
            question_id=question_id,
            answer_text=f"Answer {question_id}",
            question_text=f"Question {question_id}",
            expected_points=["Evidence"],
        )
        for question_id in range(21, 31)
    ]

    with pytest.raises(gemini_client.GeminiRequestError):
        ai_service.score_answers(answers)

    assert fake_models.calls == 1


def test_gemini_request_logs_only_duration_and_error_type(monkeypatch, caplog) -> None:
    class FailingModels:
        def generate_content(self, **request: object) -> None:
            assert "model" in request
            raise RuntimeError("sensitive-provider-detail")

    monkeypatch.setattr(
        gemini_client,
        "get_gemini_client",
        lambda: SimpleNamespace(models=FailingModels()),
    )

    with pytest.raises(gemini_client.GeminiRequestError):
        gemini_client.generate_structured_content(
            "private prompt content",
            GeminiInterviewScore,
        )

    assert "duration_ms=" in caplog.text
    assert "error_type=RuntimeError" in caplog.text
    assert "sensitive-provider-detail" not in caplog.text
    assert "private prompt content" not in caplog.text


def test_gemini_validation_log_includes_only_field_and_error_type(
    monkeypatch, caplog
) -> None:
    class InvalidConfigModels:
        def generate_content(self, **request: object) -> None:
            raise ValidationError.from_exception_data(
                "RequestConfig",
                [
                    {
                        "type": "greater_than",
                        "loc": ("response_schema", "question_id"),
                        "input": "must-not-be-logged",
                        "ctx": {"gt": 0},
                    }
                ],
            )

    monkeypatch.setattr(
        gemini_client,
        "get_gemini_client",
        lambda: SimpleNamespace(models=InvalidConfigModels()),
    )

    with pytest.raises(gemini_client.GeminiRequestError):
        gemini_client.generate_structured_content(
            "private prompt content",
            GeminiInterviewScore,
        )

    assert "error_type=ValidationError" in caplog.text
    assert "field=response_schema.question_id" in caplog.text
    assert "must-not-be-logged" not in caplog.text
    assert "private prompt content" not in caplog.text


def test_gemini_output_is_rejected_when_outside_the_scoring_range() -> None:
    with pytest.raises(ValidationError, match="less than or equal to 10"):
        GeminiAnswerScore.model_validate(
            {
                "question_id": 1,
                "score": 11,
                "feedback": "This score is outside the allowed range.",
            }
        )


def test_gemini_batch_output_requires_ten_distinct_answers() -> None:
    with pytest.raises(ValidationError, match="10 distinct questions"):
        GeminiInterviewScore.model_validate(
            {
                "answers": [
                    {"question_id": 1, "score": 7, "feedback": "Needs detail."}
                ]
            }
        )


def test_gemini_requires_an_api_key_when_its_client_is_created(monkeypatch) -> None:
    gemini_client.get_gemini_client.cache_clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is required"):
        gemini_client.get_gemini_client()


def test_startup_prints_active_provider_and_model_without_api_key(
    monkeypatch, capsys
) -> None:
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("GEMINI_API_KEY", "do-not-print-this-key")

    with TestClient(app):
        pass

    output = capsys.readouterr().out.strip()
    assert output == "AI_PROVIDER=gemini GEMINI_MODEL=gemini-3.8-flash"
    assert "do-not-print-this-key" not in output


def test_startup_prints_groq_provider_and_default_model(monkeypatch, capsys) -> None:
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "do-not-print-this-key")

    with TestClient(app):
        pass

    output = capsys.readouterr().out.strip()
    assert output == "AI_PROVIDER=groq GROQ_MODEL=openai/gpt-oss-120b"
    assert "do-not-print-this-key" not in output
