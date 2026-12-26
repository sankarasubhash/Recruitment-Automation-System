"""FastAPI application entry point."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router

app = FastAPI(
    title="Recruitment Automation System API",
    description="Shared API foundation for the recruitment automation platform.",
    version="0.1.0",
)


def _error(status_code: int, message: str) -> JSONResponse:
    """Team error format: {"success": false, "message": "...", "data": null}."""
    return JSONResponse(
        status_code=status_code, content={"success": False, "message": message, "data": None}
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return _error(exc.status_code, message)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    parts = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path", "form"))
        msg = err["msg"].removeprefix("Value error, ")
        parts.append(f"{field}: {msg}" if field else msg)
    return _error(422, "; ".join(parts) or "Invalid request")


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Report that the API process is running."""
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
