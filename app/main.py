import os
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app import models
from app.database import Base, engine
from app.routes.interview_slots import router as interview_slots_router
from app.routes.interviews import router as interviews_router
from app.services.ai_service import get_ai_provider


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    provider = get_ai_provider()
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
    print(
        f"AI_PROVIDER={provider} GEMINI_MODEL={model or 'gemini-3.8-flash'}",
        flush=True,
    )
    yield


app = FastAPI(title="Recruiting Agent API", lifespan=lifespan)
app.include_router(interview_slots_router)
app.include_router(interviews_router)
