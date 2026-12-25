# Recruiting Agent API

A FastAPI interview scheduling and assessment service using SQLAlchemy and SQLite. Mock mode is the default and requires no API key; the `.env.example` template also selects mock mode. Gemini is optional. Authentication is not configured.

## Setup

From the project directory in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The default SQLite database is `interview.db`. Tables are created when the app starts. Open the interactive API docs at `http://127.0.0.1:8000/docs`.

To use the example settings, copy `.env.example` to `.env`. This selects mock mode, so no Gemini key is needed.

## Optional Gemini provider

To switch to Gemini, edit your local `.env` file:

```dotenv
AI_PROVIDER=gemini
GEMINI_MODEL=gemini-3.8-flash
```

Set `GEMINI_API_KEY` in `.env` to your key; keep it private and do not commit `.env`. The app loads `.env` from the project root and prints only the active provider and model at startup. Restart the app after changing settings. Gemini mode sends job descriptions, candidate skills, questions, and submitted answers to Google's API; use it only in accordance with your organization's privacy requirements. Treat generated scores as decision support and retain human review.

Gemini scoring evaluates all 10 answers in one structured request, with a 60-second timeout, at most one retry, and low thinking for lower latency. If scoring fails, the API returns 503 without saving scores, leaving the interview submitted so scoring can be retried.

## Tests

Install the development dependencies and run the test suite with the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Pytest uses a separate temporary SQLite database and removes it after the test session.

## Mock scoring

In default mock mode, each answer is scored out of 10 using a deterministic rubric: relevance (0-3), specific example (0-2), actions and results (0-3), and detail (0-2). Empty answers score 0; off-topic and repeated or near-identical answers are capped at 2. Feedback includes the category breakdown and suggestions. Gemini mode instead requests structured question and scoring results from the configured model.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/interview-slots` | Create one or more interview slots |
| GET | `/api/v1/interview-slots` | List future available slots |
| POST | `/api/v1/interview-slots/{slot_id}/book` | Book a slot as a candidate |
| PATCH | `/api/v1/interview-slots/{slot_id}/response` | Accept, reschedule, or reject a booking |
| POST | `/api/v1/interviews/generate-questions` | Create an interview and generate 10 questions |
| GET | `/api/v1/interviews/{interview_id}/questions` | List the interview questions |
| POST | `/api/v1/interviews/{interview_id}/start` | Start an interview |
| POST | `/api/v1/interviews/{interview_id}/answers` | Submit all 10 answers |
| POST | `/api/v1/interviews/{interview_id}/score` | Score submitted answers |
