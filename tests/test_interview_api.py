import json
from datetime import datetime, timedelta, timezone

import httpx
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.enums import InterviewStatus
from app.models import Interview, InterviewAnswer
from app.services import groq_client
from app.services import gemini_scoring
from app.services.gemini_client import GeminiRequestError


def _slot_payload(
    *,
    start_time: datetime | None = None,
    recruiter_id: int = 1,
) -> dict[str, object]:
    start = start_time or datetime.now(timezone.utc) + timedelta(days=2)
    return {
        "recruiter_id": recruiter_id,
        "candidate_id": None,
        "job_id": 1,
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(minutes=30)).isoformat(),
    }


def _create_slot(
    client: TestClient,
    *,
    start_time: datetime | None = None,
    recruiter_id: int = 1,
) -> dict[str, object]:
    response = client.post(
        "/api/v1/interview-slots",
        json=[_slot_payload(start_time=start_time, recruiter_id=recruiter_id)],
    )
    assert response.status_code == 201, response.text
    return response.json()[0]


def _accept_slot(client: TestClient, slot_id: int) -> None:
    booked = client.post(
        f"/api/v1/interview-slots/{slot_id}/book",
        json={"candidate_id": 1},
    )
    assert booked.status_code == 200, booked.text
    accepted = client.patch(
        f"/api/v1/interview-slots/{slot_id}/response",
        json={"action": "accept", "note": "Confirmed"},
    )
    assert accepted.status_code == 200, accepted.text


def _generate_interview(client: TestClient) -> tuple[int, list[dict[str, object]]]:
    slot = _create_slot(client)
    _accept_slot(client, int(slot["id"]))
    response = client.post(
        "/api/v1/interviews/generate-questions",
        json={
            "slot_id": slot["id"],
            "job_description": (
                "Backend engineer building dependable Python APIs and SQL services, "
                "writing tests, and working with product teams."
            ),
            "candidate_skills": ["Python", "SQL", "FastAPI"],
        },
    )
    assert response.status_code == 201, response.text
    result = response.json()
    return result["interview_id"], result["questions"]


def _answer_payload(
    questions: list[dict[str, object]],
    answers: list[str] | None = None,
) -> dict[str, list[dict[str, object]]]:
    texts = answers or ["I completed the requested work and checked the result."] * 10
    return {
        "answers": [
            {"question_id": question["id"], "answer_text": texts[index]}
            for index, question in enumerate(questions)
        ]
    }


def test_all_nine_endpoint_paths_are_registered(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    operations = {
        (method.upper(), path)
        for path, methods in paths.items()
        for method in methods
    }
    assert len(operations) == 9
    assert ("POST", "/generate-questions") not in operations


def test_slot_endpoints_cover_listing_booking_overlap_reschedule_and_reject(
    client: TestClient,
) -> None:
    start = datetime.now(timezone.utc) + timedelta(days=2)
    first = _create_slot(client, start_time=start)
    later = _create_slot(client, start_time=start + timedelta(days=1))
    available = client.get("/api/v1/interview-slots")
    assert available.status_code == 200
    assert {slot["id"] for slot in available.json()} == {
        first["id"],
        later["id"],
    }

    overlapping = client.post(
        "/api/v1/interview-slots",
        json=[_slot_payload(start_time=start + timedelta(minutes=10))],
    )
    assert overlapping.status_code == 409

    early_response = client.patch(
        f"/api/v1/interview-slots/{first['id']}/response",
        json={"action": "accept"},
    )
    assert early_response.status_code == 409

    booking = client.post(
        f"/api/v1/interview-slots/{first['id']}/book",
        json={"candidate_id": 1},
    )
    assert booking.status_code == 200
    assert booking.json()["status"] == "booked"
    double_booking = client.post(
        f"/api/v1/interview-slots/{first['id']}/book",
        json={"candidate_id": 2},
    )
    assert double_booking.status_code == 409

    overlapping_reschedule = client.patch(
        f"/api/v1/interview-slots/{first['id']}/response",
        json={
            "action": "reschedule",
            "new_start_time": later["start_time"],
            "new_end_time": later["end_time"],
        },
    )
    assert overlapping_reschedule.status_code == 409

    new_start = start + timedelta(days=2)
    rescheduled = client.patch(
        f"/api/v1/interview-slots/{first['id']}/response",
        json={
            "action": "reschedule",
            "note": "Please move the interview.",
            "new_start_time": new_start.isoformat(),
            "new_end_time": (new_start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert rescheduled.status_code == 200
    assert rescheduled.json()["status"] == "reschedule_requested"
    accepted = client.patch(
        f"/api/v1/interview-slots/{first['id']}/response",
        json={"action": "accept"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    reject_slot = _create_slot(
        client,
        start_time=start + timedelta(days=3),
        recruiter_id=2,
    )
    assert client.post(
        f"/api/v1/interview-slots/{reject_slot['id']}/book",
        json={"candidate_id": 1},
    ).status_code == 200
    rejected = client.patch(
        f"/api/v1/interview-slots/{reject_slot['id']}/response",
        json={"action": "reject", "note": "Candidate requested a different date."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    assert client.post(
        "/api/v1/interview-slots/999999/book",
        json={"candidate_id": 1},
    ).status_code == 404
    assert client.patch(
        "/api/v1/interview-slots/999999/response",
        json={"action": "accept"},
    ).status_code == 404


def test_generation_and_question_read_endpoints_enforce_acceptance_and_privacy(
    client: TestClient,
) -> None:
    slot = _create_slot(client)
    request_body = {
        "slot_id": slot["id"],
        "job_description": "Backend role building Python services.",
        "candidate_skills": ["Python", "SQL"],
    }
    not_accepted = client.post(
        "/api/v1/interviews/generate-questions",
        json=request_body,
    )
    assert not_accepted.status_code == 409

    _accept_slot(client, int(slot["id"]))
    generated = client.post(
        "/api/v1/interviews/generate-questions",
        json=request_body,
    )
    assert generated.status_code == 201
    result = generated.json()
    assert len(result["questions"]) == 10
    assert all("expected_points" not in question for question in result["questions"])

    repeated = client.post(
        "/api/v1/interviews/generate-questions",
        json=request_body,
    )
    assert repeated.status_code == 409

    interview_id = result["interview_id"]
    fetched = client.get(f"/api/v1/interviews/{interview_id}/questions")
    assert fetched.status_code == 200
    assert len(fetched.json()["questions"]) == 10
    assert all(
        "expected_points" not in question
        for question in fetched.json()["questions"]
    )
    assert client.get("/api/v1/interviews/999999/questions").status_code == 404


def test_groq_question_generation_failure_returns_503_without_saving(
    client: TestClient,
    monkeypatch,
) -> None:
    slot = _create_slot(client)
    _accept_slot(client, int(slot["id"]))
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    calls = 0

    def fail_groq_request(_url: str, **_kwargs: object):
        nonlocal calls
        calls += 1
        return httpx.Response(500)

    monkeypatch.setattr(groq_client.httpx, "post", fail_groq_request)

    response = client.post(
        "/api/v1/interviews/generate-questions",
        json={
            "slot_id": slot["id"],
            "job_description": "Backend role building Python services.",
            "candidate_skills": ["Python", "SQL"],
        },
    )

    assert response.status_code == 503
    assert "please try again" in response.json()["detail"]
    assert calls == 2
    with SessionLocal() as db:
        assert db.query(Interview).count() == 0


def test_interview_lifecycle_wrong_order_and_missing_ids(client: TestClient) -> None:
    interview_id, questions = _generate_interview(client)
    answers = _answer_payload(questions)

    assert client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=answers,
    ).status_code == 409
    assert client.post(
        f"/api/v1/interviews/{interview_id}/score"
    ).status_code == 409

    started = client.post(f"/api/v1/interviews/{interview_id}/start")
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert client.post(f"/api/v1/interviews/{interview_id}/start").status_code == 409

    submitted = client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=answers,
    )
    assert submitted.status_code == 200
    assert submitted.json()["submitted_answers"] == 10
    assert client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=answers,
    ).status_code == 409

    scored = client.post(f"/api/v1/interviews/{interview_id}/score")
    assert scored.status_code == 200
    result = scored.json()
    assert result["status"] == "scored"
    assert len(result["answers"]) == 10
    assert result["total_score"] == sum(answer["score"] for answer in result["answers"])
    assert client.post(f"/api/v1/interviews/{interview_id}/score").status_code == 409

    assert client.post(
        "/api/v1/interviews/generate-questions",
        json={
            "slot_id": 999999,
            "job_description": "Backend role",
            "candidate_skills": [],
        },
    ).status_code == 404
    assert client.post("/api/v1/interviews/999999/start").status_code == 404
    assert client.post(
        "/api/v1/interviews/999999/answers",
        json=answers,
    ).status_code == 404
    assert client.post("/api/v1/interviews/999999/score").status_code == 404


def test_mock_scoring_rewards_strong_responses_and_penalizes_weak_ones(
    client: TestClient,
) -> None:
    interview_id, questions = _generate_interview(client)
    started = client.post(f"/api/v1/interviews/{interview_id}/start")
    assert started.status_code == 200

    copied_answer = (
        "In my last project, I built a Python REST API for order processing, "
        "added validation and integration tests, and reduced failed requests "
        "by 30% after release."
    )
    answers = [
        copied_answer,
        (
            "I used SQL and Python in a reporting project, optimized a slow query "
            "with an index, then measured a 40% faster response and checked totals "
            "against source data."
        ),
        (
            "During a production incident, I reproduced a slow report, paired with "
            "a teammate, removed redundant SQL queries, and confirmed the report "
            "loaded faster in staging."
        ),
        (
            "For example, I prioritized a production bug by user impact and deadline, "
            "assigned a teammate to an independent task, and shipped the fix without "
            "delaying the release."
        ),
        (
            "In my previous role, a reviewer said my API tests missed invalid input; "
            "I added validation tests, updated the checklist, and prevented the same "
            "issue in later releases."
        ),
        (
            "For my first service project, I confirmed user needs and success criteria, "
            "inspected the Python code and database, then delivered a tested API change "
            "and reviewed feedback."
        ),
        (
            "Once, I missed an empty-dataset case in a report; I fixed the query "
            "handling, added a regression test, and verified the report succeeded "
            "with no records."
        ),
        "",
        copied_answer,
        (
            "My favorite hobby is baking sourdough bread. I enjoy experimenting with "
            "different flour, sharing loaves with friends, and listening to music "
            "while the dough rises."
        ),
    ]
    submitted = client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=_answer_payload(questions, answers),
    )
    assert submitted.status_code == 200

    scored = client.post(f"/api/v1/interviews/{interview_id}/score")
    assert scored.status_code == 200, scored.text
    result = scored.json()
    per_question = {item["question_id"]: item for item in result["answers"]}
    scores = [per_question[question["id"]]["score"] for question in questions]

    assert min(scores[:7]) >= 7
    assert scores[7] == 0
    assert scores[8] <= 2
    assert scores[9] <= 2
    assert sum(scores[:7]) / 7 > sum(scores[7:]) / 3
    assert all(per_question[question["id"]]["feedback"] for question in questions)


def test_gemini_scoring_failure_returns_503_without_saving_scores(
    client: TestClient,
    monkeypatch,
) -> None:
    interview_id, questions = _generate_interview(client)
    assert client.post(f"/api/v1/interviews/{interview_id}/start").status_code == 200
    assert client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=_answer_payload(questions),
    ).status_code == 200
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    def fail_scoring(*args, **kwargs):
        assert len(args) == 3 and not kwargs
        raise GeminiRequestError("Gemini request failed; please retry.")

    monkeypatch.setattr(gemini_scoring, "generate_structured_content", fail_scoring)

    response = client.post(f"/api/v1/interviews/{interview_id}/score")

    assert response.status_code == 503
    assert "no scores were saved" in response.json()["detail"]
    with SessionLocal() as db:
        interview = db.get(Interview, interview_id)
        saved_answers = (
            db.query(InterviewAnswer)
            .filter(InterviewAnswer.interview_id == interview_id)
            .all()
        )
        assert interview is not None
        assert interview.status == InterviewStatus.SUBMITTED
        assert interview.total_score is None
        assert all(answer.score is None for answer in saved_answers)
        assert all(answer.feedback is None for answer in saved_answers)


def test_groq_rate_limit_returns_503_and_scoring_can_be_retried(
    client: TestClient,
    monkeypatch,
) -> None:
    interview_id, questions = _generate_interview(client)
    assert client.post(f"/api/v1/interviews/{interview_id}/start").status_code == 200
    assert client.post(
        f"/api/v1/interviews/{interview_id}/answers",
        json=_answer_payload(questions),
    ).status_code == 200
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    success_payload = {
        "answers": [
            {
                "question_id": question["id"],
                "score": 7,
                "feedback": "The answer gives a relevant example.",
            }
            for question in questions
        ]
    }
    responses = [
        httpx.Response(429, headers={"Retry-After": "30"}),
        httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps(success_payload)}},
                ]
            },
        ),
    ]
    calls = 0

    def fake_groq_request(_url: str, **_kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        return responses.pop(0)

    monkeypatch.setattr(groq_client.httpx, "post", fake_groq_request)

    rate_limited = client.post(f"/api/v1/interviews/{interview_id}/score")

    assert rate_limited.status_code == 503
    assert rate_limited.json()["detail"] == "AI limit reached; please retry later."
    assert rate_limited.headers["Retry-After"] == "30"
    with SessionLocal() as db:
        interview = db.get(Interview, interview_id)
        saved_answers = (
            db.query(InterviewAnswer)
            .filter(InterviewAnswer.interview_id == interview_id)
            .all()
        )
        assert interview is not None
        assert interview.status == InterviewStatus.SUBMITTED
        assert interview.total_score is None
        assert len(saved_answers) == 10
        assert all(answer.score is None for answer in saved_answers)

    retried = client.post(f"/api/v1/interviews/{interview_id}/score")

    assert retried.status_code == 200, retried.text
    assert retried.json()["status"] == "scored"
    assert retried.json()["total_score"] == 70
    assert calls == 2
