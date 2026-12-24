# Architecture

## High-level view

The React + Vite frontend calls the versioned FastAPI API. The backend is grouped by recruitment domain under `backend/app/modules`, with shared configuration, database access, schemas, and integrations under `core`, `schemas`, and `services`. PostgreSQL is the planned system of record. Alembic is prepared for future schema migrations; no tables are defined yet.

```text
Browser (React) -> FastAPI (/api/v1) -> SQLAlchemy -> PostgreSQL
                                  -> integration services (planned)
```

## Frontend, backend, and database

The frontend API client reads `VITE_API_BASE_URL`. The backend exposes a health endpoint and a central router with empty domain routers. Domain services will own application behavior; route handlers should validate input and delegate to services. SQLAlchemy sessions are provided through a shared FastAPI dependency. Database models and CRUD behavior will be added through reviewed feature work and migrations.

## AI and external services

The planned LLM adapter uses Groq for approved language-model tasks. Langfuse will capture and monitor model traces. Resume files will use an object storage adapter for Azure Blob Storage or AWS S3; local `storage/resumes` folders are placeholders for development only. Email delivery will use the shared email service. Credentials belong in environment variables and must never be committed.

## Local services

Docker Compose defines PostgreSQL, backend, and frontend services. PostgreSQL data persists in a named volume. GitHub Actions installs backend/frontend dependencies and checks Python compilation and the frontend production build.
