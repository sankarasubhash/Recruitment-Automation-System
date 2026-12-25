"""Transactional outbox delivery. SMTP acceptance does not prove inbox delivery."""

import asyncio
import logging
import time
from email.message import EmailMessage
from html import escape

import aiosmtplib
from aiosmtplib import errors
from sqlalchemy import select, update

from .service import outbox


def compose(row, sender):
    message = EmailMessage()
    message["From"] = sender
    message["To"] = row.recipient
    if len(message["To"].addresses) != 1 or message["To"].defects:
        raise ValueError("Invalid recipient")
    message["Subject"] = row.subject
    message["Message-ID"] = row.message_id
    message.set_content(row.body)
    paragraphs = "".join(
        f'<p style="margin:0 0 18px">{escape(p)}</p>'
        for p in row.body.split("\n\n")
    )
    message.add_alternative(f"""<!doctype html>
<html lang="en"><body style="background:#edf3f6;margin:0;padding:28px 12px">
<div style="max-width:540px;margin:auto;background:white;border-top:5px solid #147970;
padding:32px;font:16px/1.6 Arial,sans-serif;color:#22374a">
<div style="color:#147970;font-size:12px;letter-spacing:2px">RECRUITMENT TEAM</div>
<h1 style="font-size:24px;line-height:1.3">{escape(row.subject)}</h1>
{paragraphs}
<div style="border-top:1px solid #dde6eb;padding-top:14px;color:#536778;font-size:13px">
Application reference #{row.application_id}</div></div></body></html>""", subtype="html")
    return message


def smtp_transport(settings, sender):
    """Explicit TLS transport for a configured team SMTP account."""
    if not settings.smtp_host or not sender:
        raise ValueError("SMTP host and sender are required")

    async def send(row):
        implicit = settings.smtp_port == 465
        await aiosmtplib.send(
            compose(row, sender), hostname=settings.smtp_host, port=settings.smtp_port,
            username=settings.smtp_username or None, password=settings.smtp_password or None,
            use_tls=implicit, start_tls=not implicit, timeout=10,
        )
    return send


async def deliver_one(sessions, send):
    c = outbox.c
    ready = (c.status == "queued") & (c.next_attempt <= int(time.time()))
    with sessions.begin() as db:
        key = db.scalar(select(c.approval_id).where(ready).order_by(c.approval_id).limit(1))
        if key is None:
            return False
        row = db.execute(
            update(outbox).where(c.approval_id == key, ready)
            .values(status="sending", attempts=c.attempts + 1).returning(*c)
        ).first()
    if row is None:
        return False

    transient = False
    try:
        await send(row)
        state = "accepted"
    except errors.SMTPRecipientsRefused as exc:
        transient = bool(exc.recipients) and all(400 <= r.code < 500 for r in exc.recipients)
        state = "failed"
    except errors.SMTPResponseException as exc:
        transient = 400 <= exc.code < 500
        state = "failed"
    except errors.SMTPConnectError:
        transient = True
        state = "failed"
    except (ValueError, errors.SMTPNotSupported):
        state = "failed"
    except Exception:
        # Lost acknowledgement: resending could duplicate a successfully delivered email.
        state = "review"
        logging.warning("Check SMTP acceptance for approval %s before resending", key)

    delay = 0
    if transient and row.attempts < 3:
        state = "queued"
        delay = 10 * row.attempts
    with sessions.begin() as db:
        db.execute(update(outbox).where(c.approval_id == key, c.status == "sending")
                   .values(status=state, next_attempt=int(time.time()) + delay))
    return True


async def run_worker(sessions, send):
    while True:
        if not await deliver_one(sessions, send):
            await asyncio.sleep(1)
