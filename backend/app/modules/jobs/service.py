from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.modules.jobs.schemas import JobCreate, JobUpdate


def create_job(
    db: Session,
    job_data: JobCreate,
    created_by: int,
) -> Job:
    """Create a new job."""

    job = Job(
        title=job_data.title,
        description=job_data.description,
        requirements=job_data.requirements,
        location=job_data.location,
        experience_required=job_data.experience_required,
        created_by=created_by,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


def get_jobs(db: Session) -> list[Job]:
    """Return all jobs."""

    result = db.execute(
        select(Job).order_by(Job.id.desc())
    )

    return list(result.scalars().all())


def get_job(
    db: Session,
    job_id: int,
) -> Job | None:
    """Return a job by ID."""

    result = db.execute(
        select(Job).where(Job.id == job_id)
    )

    return result.scalar_one_or_none()


def update_job(
    db: Session,
    job: Job,
    job_data: JobUpdate,
) -> Job:
    """Update an existing job."""

    update_data = job_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(job, field, value)

    db.commit()
    db.refresh(job)

    return job


def delete_job(
    db: Session,
    job: Job,
) -> None:
    """Delete an existing job."""

    db.delete(job)
    db.commit()