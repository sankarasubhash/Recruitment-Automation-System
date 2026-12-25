"""Local demo only. Delivery is restricted to Mailpit on loopback."""

import asyncio
from contextlib import asynccontextmanager, suppress

import aiosmtplib

from app.modules.notifications.delivery import compose, run_worker
from tests.approval_demo import create_demo


async def to_mailpit(row):
    if not row.recipient.endswith("@example.invalid"):
        raise ValueError("Only fictional addresses allowed")
    await aiosmtplib.send(
        compose(row, "hiring@example.invalid"), hostname="127.0.0.1", port=1026,
        start_tls=False, timeout=5,
    )


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(run_worker(app.state.sessions, to_mailpit))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def create_mail_demo():
    app = create_demo()
    app.router.lifespan_context = lifespan
    return app
