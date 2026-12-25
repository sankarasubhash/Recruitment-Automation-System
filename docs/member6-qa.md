# Member 6 approval and notification handoff

## What works locally

The recruiter reviews pending applications assigned to them. One decision saves the
outcome, classification, reviewer, time and reason alongside a recruiter notification
and a candidate email in one transaction. A second decision cannot replace the first.
Classification applies to one application. The resume file is never moved or renamed.

| Method and path | Purpose | Checks |
| --- | --- | --- |
| GET /api/v1/approvals | Pending requests with candidate, job and interview score | Only assigned rows. Limit 1 to 100, default 20. Offset starts at 0. |
| POST /api/v1/approvals/{approval_id}/decision | Submit approve or reject with a reason | 404 missing or unassigned, 409 decided, 422 invalid input |
| GET /api/v1/notifications | Recruiter's messages, newest first | Same paging limits |
| PATCH /api/v1/notifications/{notification_id}/read | Mark one message read | Repeatable. 404 if missing or someone else's |

The GitHub draft combines both decisions. The assignment counts three approval
routes. Confirm this difference before merge. The preview is demo-only.

## Run the demo

From backend with the team's Python environment active, start Mailpit in one
terminal and the API in another. Use only loopback addresses and no relay.

~~~powershell
mailpit --listen 127.0.0.1:8025 --smtp 127.0.0.1:1026
~~~

~~~powershell
python -m uvicorn tests.mail_demo:create_mail_demo --factory --host 127.0.0.1 --port 8020
~~~

Open http://127.0.0.1:8020/docs and http://127.0.0.1:8025.
Restarting this API creates fresh fictional data. Mailpit keeps earlier messages
until its inbox is reset. The demo uses a fixed fictional recruiter. Never deploy it.

1. List approvals. Expect Rahul (1) and Priya (2).
2. Submit approval 1 with {"decision":"approve","reason":"Demo selection"}.
3. Submit approval 2 with {"decision":"reject","reason":"Demo rejection"}.
4. Confirm the pending list is empty. Read the latest notification by its returned ID.
5. Check GET /demo/email-preview and both Mailpit messages. Only the candidate
   greeting, role, outcome and application reference should appear. Internal notes stay private.
6. Repeat either decision. Expect 409 and no additional email.

## QA evidence

Run python -m pytest -q from backend. On Windows run python tests/run_postgres.py
for a separate PostgreSQL test cluster. Set PG_BIN if PostgreSQL 18 is installed
outside its default location. This script starts its own password-protected local
instance, runs the integration tests and stops it. Do not point it at shared data.

Latest run: 20 passed on SQLite and the same 20 passed on PostgreSQL 18.
One upstream Starlette/AnyIO deprecation warning. Mailpit separately captured one
selection and one rejection email. SMTP acceptance does not confirm inbox delivery.

| Area | Evidence | Expected result |
| --- | --- | --- |
| Queue | Both databases | Assigned and pending only, stable pages, invalid bounds rejected |
| Decisions | Both databases | Both outcomes, private reason, no duplicate queue entry |
| Invalid inputs | Both databases | Reject blank reasons, unsupported decisions and injected recruiter IDs |
| Concurrency | Both databases | Two competing requests yield one success and one conflict |
| Transaction | Both databases | Queue failure rolls back the entire decision |
| Notifications | Both databases | No cross-user reads or updates, repeated read stays read |
| Access | Both databases | Shared app fails closed with 503 until authentication is connected |
| Delivery | Simulated SMTP | Temporary failures retry after 10 and 20 seconds. Permanent failure stops. Uncertain acknowledgement requires review. |
| Trace reporting | Mock client | Skip missing trace. Client failure leaves saved decision intact. No candidate text sent. |

## Issue log

| ID | Reproduction and expected behavior | Observed and disposition |
| --- | --- | --- |
| QA-01 | Build a test message with HTML in its body and verify escaped output | Test fixture called an unavailable row method. Fixed fixture. Escaping test passed. |
| QA-02 | Initialize disposable PostgreSQL on Windows | Password input via dash failed. Switched to a temporary file removed after initialization. Rerun passed. |
| INT-01 | Call shared API as a signed-in recruiter | Authentication is a placeholder on dev. Shared endpoints deliberately return 503 until integrated. |
| INT-02 | Complete an interview in the shared app and review it | Shared application, interview and approval tables and migrations are pending. Demo fixtures supply the records. |

## Before deployment

- Auth owner: replace require_recruiter with a verified, role-checked identity dependency.
  Agree recruiter versus HR permissions and test 401, 403 and assignment boundaries.
  Never accept a caller-supplied recruiter ID.
- Interview and database owners: agree on IDs, assignment, score, optional trace ID,
  candidate contact lookup and retention. Add reviewed Alembic migrations for the
  provisional tables. Link the final status to the shared application in the same
  transaction. Ensure one decision per approval stage. No shared migrations applied.
- AI owner: after privacy approval, provide an existing opaque interview trace ID
  and inject the team's Langfuse 2.x client as app.state.approval_evaluator.
  The optional categorical recruiter_decision is a human outcome, not an AI accuracy
  score. Verify ingestion and flush with the team's test project. No live export tested.
- Operations: configure a verified sender and TLS SMTP settings via secrets. Run
  run_worker with the shared session factory and smtp_transport in a supervised
  process. Review failed, review and stale sending rows against provider logs
  before requeueing. A crash after SMTP acceptance can leave a sending row.
  No external delivery or production worker was enabled.
- Frontend owner: verify the four calls in the recruiter UI and confirm the agreed
  response shape. Recheck dev and run team CI before merging.
