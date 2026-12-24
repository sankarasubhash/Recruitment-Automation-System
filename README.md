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
