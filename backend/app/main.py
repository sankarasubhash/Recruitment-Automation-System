"""FastAPI application entry point."""

from fastapi import FastAPI

from app.api.router import api_router

app = FastAPI(
    title="Recruitment Automation System API",
    description="Shared API foundation for the recruitment automation platform.",
    version="0.1.0",
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Report that the API process is running."""
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
