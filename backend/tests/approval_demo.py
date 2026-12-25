"""Local Swagger example with fictional records. Never connects to the team database."""

import os
from uuid import uuid4
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from sqlalchemy.pool import NullPool
from app.modules.notifications.router import router as notifications
from app.modules.notifications.service import metadata, inbox, outbox

from app.core.database import get_db
from app.modules.approvals.router import require_recruiter, router
from app.modules.approvals.service import queue


def create_demo() -> FastAPI:
    demo = FastAPI(title="Member 6 | Pending approvals (fictional data)")
    demo.include_router(router, prefix="/api/v1/approvals", tags=["approvals"])
    demo.include_router(notifications, prefix="/api/v1/notifications", tags=["notifications"])
    demo.state.temp = TemporaryDirectory()
    if "MEMBER6_TEST_PORT" in os.environ:
        url = URL.create("postgresql+psycopg", username="demo",
                         password=os.environ["MEMBER6_TEST_PASSWORD"], host="127.0.0.1",
                         port=int(os.environ["MEMBER6_TEST_PORT"]), database="postgres")
        schema = "demo_" + uuid4().hex
        engine = create_engine(url, poolclass=NullPool,
                               connect_args={"options": f"-csearch_path={schema}"})
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
    else:
        engine = create_engine(f"sqlite:///{demo.state.temp.name}/approvals.db", poolclass=NullPool)
    queue.create(engine)
    metadata.create_all(engine)
    records = [
        (1, "Rahul", "pending", "maya", 88),
        (2, "Priya", "pending", "maya", 92),
        (3, "Alex", "approved", "maya", 80),
        (4, "Sam", "pending", "another", 75),
        (5, "Jo", "rejected", "maya", 60),
    ]
    with engine.begin() as connection:
        connection.execute(inbox.insert().values(
            recipient_id="maya", application_id=101, message="Rahul's results are ready."
        ))
        connection.execute(inbox.insert().values(
            recipient_id="another", application_id=104, message="Private notification."
        ))
        for number, name, status, owner, score in records:
            connection.execute(queue.insert().values(
                approval_id=number, application_id=100 + number, recruiter_id=owner,
                candidate_email=f"{name.lower()}@example.invalid", candidate_name=name, job_title="Python Developer",
                interview_score=score, status=status,
            ))

    sessions = sessionmaker(engine)

    def demo_session():
        with sessions() as session:
            yield session

    demo.dependency_overrides[get_db] = demo_session
    demo.dependency_overrides[require_recruiter] = lambda: "maya"
    demo.state.sessions = sessions

    @demo.get("/demo/email-preview", tags=["Demo only"])
    def preview():
        """Fictional messages and their current delivery status."""
        with sessions() as db:
            return [dict(row) for row in db.execute(select(outbox)).mappings()]

    return demo
