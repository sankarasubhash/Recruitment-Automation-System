from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app import models
from app.database import Base, engine
from app.routes.interview_slots import router as interview_slots_router
from app.routes.interviews import router as interviews_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Recruiting Agent API", lifespan=lifespan)
app.include_router(interview_slots_router)
app.include_router(interviews_router)
