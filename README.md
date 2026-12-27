# Recruitment Automation System

A shared foundation for a six-developer recruitment automation project. The repository provides a modular FastAPI backend, a React + Vite frontend, PostgreSQL configuration, local Docker services, and team documentation. Feature modules are scaffolds; business workflows and database tables have not been implemented yet.

## Technology stack

- Frontend: React 18, Vite, Axios
- Backend: Python 3.11+, FastAPI, SQLAlchemy, Alembic
- Database: PostgreSQL 16
- Planned integrations: Groq, Langfuse, Azure Blob Storage or AWS S3
- Local containers: Docker Compose
- CI: GitHub Actions

## Project structure

```text
backend/                 FastAPI application, module scaffolds, migrations, and tests
frontend/                React application and API client
storage/resumes/         Local development storage placeholders
docs/                    Architecture, workflow, API, data, and team guidance
scripts/                 Shared project scripts
.github/workflows/       Continuous integration
docker-compose.yml       PostgreSQL, backend, and frontend development services
```

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm
- PostgreSQL 16 locally, or Docker Desktop for the Compose setup

## Local setup

Clone the shared repository and move into it:

```bash
git clone https://github.com/sankarasubhash/Recruitment-Automation-System.git
cd Recruitment-Automation-System
```

Create local environment files from the examples. Keep the resulting `.env` files private:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

On Windows PowerShell, use `Copy-Item backend/.env.example backend/.env` and `Copy-Item frontend/.env.example frontend/.env`.

## Backend

Start PostgreSQL separately and set `DATABASE_URL` in `backend/.env`, or use the Docker instructions below. Then:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The health check is at `http://localhost:8000/health`; interactive API docs are at `http://localhost:8000/docs`.

## Frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` to configure the API client.

## Docker Compose

From the repository root, start PostgreSQL, FastAPI, and Vite together:

```bash
docker compose up --build
```

The services are available at `http://localhost:8000`, `http://localhost:8000/docs`, and `http://localhost:5173`. Compose uses a persistent `postgres_data` volume. For local development its database password and fallback signing key are intentionally simple; replace them before using any shared or deployed environment. Stop services with `docker compose down` (the database volume remains); remove stored development data with `docker compose down -v`.

## Team workflow

Use `dev` as the integration branch. Developers should create short feature branches from the latest `dev`, open pull requests back to `dev`, and keep changes within the shared project structure. See [development guidelines](docs/development-guidelines.md) for review and integration conventions.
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

## Optional Groq provider

To use Groq instead, set `AI_PROVIDER=groq` and `GROQ_API_KEY` in the project `.env`. `GROQ_MODEL` is optional and defaults to `openai/gpt-oss-120b`. Groq is used for both question generation and scoring. The service submits the job description, candidate skills, questions, and answers to Groq; follow your organization's privacy requirements and keep generated scores subject to human review.

Groq requests use a 60-second timeout. For a 429 rate limit, the service waits and retries once when `Retry-After` is 20 seconds or less. Otherwise, it returns 503 and forwards `Retry-After` when provided. Failed question generation saves no interview; failed scoring leaves the interview submitted with its answers intact, so scoring can be retried without resubmitting them.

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
