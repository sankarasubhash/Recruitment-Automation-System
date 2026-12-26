from pydantic import BaseModel, ConfigDict


class JobCreate(BaseModel):
    title: str
    description: str
    requirements: str
    location: str | None = None
    experience_required: str | None = None


class JobUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    requirements: str | None = None
    location: str | None = None
    experience_required: str | None = None
    status: str | None = None


class JobResponse(BaseModel):
    id: int
    title: str
    description: str
    requirements: str
    location: str | None
    experience_required: str | None
    status: str
    created_by: int

    model_config = ConfigDict(from_attributes=True)