import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.approval_demo import create_demo

URL = "/api/v1/approvals"


@pytest.fixture
def client():
    with TestClient(create_demo()) as demo:
        yield demo


def test_pending_only_for_current_recruiter(client):
    response = client.get(URL)
    assert response.status_code == 200
    rows = response.json()["items"]
    assert [row["candidate_name"] for row in rows] == ["Rahul", "Priya"]
    assert all(row["status"] == "pending" and "recruiter_id" not in row for row in rows)


def test_paging(client):
    first = client.get(URL, params={"limit": 1}).json()
    last = client.get(URL, params={"limit": 1, "offset": 1}).json()
    assert first["has_more"] and first["items"][0]["approval_id"] == 1
    assert not last["has_more"] and last["items"][0]["approval_id"] == 2
    assert client.get(URL, params={"offset": 2}).json()["items"] == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_invalid_page(client, params):
    assert client.get(URL, params=params).status_code == 422


def test_demo_does_not_unlock_shared_app():
    with TestClient(app) as client:
        assert client.get(URL, params={"recruiter_id": "maya"}).status_code == 503


POST = URL + "/1/decision"
BODY = {"decision": "approve", "reason": "Private recruiter notes"}
NOTES = "/api/v1/notifications"


@pytest.mark.parametrize("choice,status,label,phrase", [
    ("approve", "approved", "selected", "next stage"),
    ("reject", "rejected", "rejected", "not be moving forward"),
])
def test_decision(client, choice, status, label, phrase):
    response = client.post(POST, json={**BODY, "decision": choice})
    assert response.status_code == 200
    assert response.json()["classification"] == label
    assert response.json()["status"] == status
    assert [r["approval_id"] for r in client.get(URL).json()["items"]] == [2]
    assert client.post(POST, json=BODY).status_code == 409
    emails = client.get("/demo/email-preview").json()
    assert len(emails) == 1 and phrase in emails[0]["body"]
    assert BODY["reason"] not in emails[0]["body"]
    assert status in client.get(NOTES).json()[0]["message"]


def test_private_and_unknown(client):
    for key in (4, 999):
        assert client.post(f"{URL}/{key}/decision", json=BODY).status_code == 404
    assert client.get("/demo/email-preview").json() == []


def test_invalid_decision(client):
    for change in ({"reason": "  "}, {"decision": "maybe"}, {"recruiter_id": "another"}):
        assert client.post(POST, json={**BODY, **change}).status_code == 422


def test_notifications(client):
    initial = client.get(NOTES).json()
    assert len(initial) == 1 and not initial[0]["is_read"]
    assert client.patch(NOTES + "/2/read").status_code == 404
    for _ in range(2):
        assert client.patch(NOTES + "/1/read").json()["is_read"]
    assert client.get(NOTES).json()[0]["is_read"]


def test_atomic_rollback(client, monkeypatch):
    from app.modules.approvals import service

    def fail(*args):
        raise RuntimeError("Queue failed")

    monkeypatch.setattr(service, "record_outcome", fail)
    with pytest.raises(RuntimeError):
        client.post(POST, json=BODY)
    assert len(client.get(URL).json()["items"]) == 2
    assert client.get("/demo/email-preview").json() == []


def test_concurrent_decisions(client):
    from concurrent.futures import ThreadPoolExecutor

    def send(choice):
        return client.post(POST, json={**BODY, "decision": choice}).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(send, ["approve", "reject"])) == [200, 409]
    assert len(client.get("/demo/email-preview").json()) == 1


def test_shared_app_protected():
    with TestClient(app) as shared:
        assert shared.get(NOTES).status_code == 503
        assert shared.patch(NOTES + "/1/read").status_code == 503
        assert shared.post(POST, json=BODY).status_code == 503
        assert shared.get("/demo/email-preview").status_code == 404


def test_trace_after_commit_only(client):
    from unittest.mock import Mock
    from sqlalchemy import update
    from app.modules.approvals.service import queue

    trace = "a" * 32
    with client.app.state.sessions.begin() as db:
        db.execute(update(queue).where(queue.c.approval_id == 1).values(trace_id=trace))
    sink = Mock()
    client.app.state.approval_evaluator = sink
    sink.score.side_effect = RuntimeError("offline")
    assert client.post(POST, json=BODY).status_code == 200
    assert client.post(POST, json=BODY).status_code == 409
    sink.score.assert_called_once_with(trace_id=trace, name="recruiter_decision",
                                       value="approved", data_type="CATEGORICAL")
    assert len(client.get("/demo/email-preview").json()) == 1


def test_missing_trace_skips_reporting(client):
    from unittest.mock import Mock

    sink = Mock()
    client.app.state.approval_evaluator = sink
    assert client.post(POST, json=BODY).status_code == 200
    sink.score.assert_not_called()
