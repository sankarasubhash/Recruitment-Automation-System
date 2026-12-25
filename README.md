# Recruiting Agent API

A FastAPI interview scheduling and assessment service using SQLAlchemy and SQLite. Question generation and answer scoring run in deterministic mock mode; no AI provider or authentication is configured.

## Setup

From the project directory in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The default SQLite database is `interview.db`. Tables are created when the app starts. Open the interactive API docs at `http://127.0.0.1:8000/docs`.

## Tests

Install the development dependencies and run the test suite:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Pytest uses a separate temporary SQLite database and removes it after the test session.

## Mock scoring

Each answer is scored out of 10 using a deterministic rubric: relevance (0-3), specific example (0-2), actions and results (0-3), and detail (0-2). Empty answers score 0; off-topic and repeated or near-identical answers are capped at 2. Feedback includes the category breakdown and suggestions. This is a mock heuristic, not an AI evaluation.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/interview-slots` | Create one or more interview slots |
| GET | `/api/v1/interview-slots` | List future available slots |
| POST | `/api/v1/interview-slots/{slot_id}/book` | Book a slot as a candidate |
| PATCH | `/api/v1/interview-slots/{slot_id}/response` | Accept, reschedule, or reject a booking |
| POST | `/api/v1/interviews/generate-questions` | Create an interview and generate 10 mock questions |
| GET | `/api/v1/interviews/{interview_id}/questions` | List the interview questions |
| POST | `/api/v1/interviews/{interview_id}/start` | Start an interview |
| POST | `/api/v1/interviews/{interview_id}/answers` | Submit all 10 answers |
| POST | `/api/v1/interviews/{interview_id}/score` | Score submitted answers |
