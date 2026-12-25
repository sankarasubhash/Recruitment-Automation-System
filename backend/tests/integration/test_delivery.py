import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiosmtplib.errors import SMTPDataError, SMTPServerDisconnected
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.modules.notifications.delivery import compose, deliver_one
from app.modules.notifications.service import outbox
from tests.approval_demo import create_demo


@pytest.fixture
def sessions():
    app = create_demo()
    with TestClient(app) as client:
        result = client.post("/api/v1/approvals/1/decision",
                             json={"decision": "approve", "reason": "Private notes"})
        assert result.status_code == 200
        yield app.state.sessions


def state(sessions):
    with sessions() as db:
        return db.execute(outbox.select()).one()


def test_personalized_email_and_no_resend(sessions):
    row = state(sessions)
    msg = compose(SimpleNamespace(**{**row._mapping, "body": row.body + "<script>"}), "hr@example.invalid")
    html = msg.get_body().get_content()
    assert "Hello Rahul" in html and "Private notes" not in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "next stage" in msg.get_body(("plain",)).get_content()
    send = AsyncMock()
    for _ in range(2):
        asyncio.run(deliver_one(sessions, send))
    send.assert_awaited_once()
    assert state(sessions).status == "accepted"


@pytest.mark.parametrize("error,expected", [
    (SMTPDataError(550, "refused"), "failed"),
    (SMTPServerDisconnected("lost acknowledgement"), "review"),
])
def test_no_unsafe_retry(sessions, error, expected):
    send = AsyncMock(side_effect=error)
    asyncio.run(deliver_one(sessions, send))
    assert state(sessions).status == expected
    assert not asyncio.run(deliver_one(sessions, send))


def test_bounded_retry(sessions):
    send = AsyncMock(side_effect=SMTPDataError(451, "busy"))
    for expected in ["queued", "queued", "failed"]:
        with sessions.begin() as db:
            db.execute(update(outbox).values(next_attempt=0))
        asyncio.run(deliver_one(sessions, send))
        assert state(sessions).status == expected
        assert not asyncio.run(deliver_one(sessions, send))
    assert state(sessions).attempts == 3
