"""Central API router registration."""

from fastapi import APIRouter

from app.modules.approvals.router import router as approvals_router
from app.modules.applications.router import router as applications_router
from app.modules.auth.router import router as auth_router
from app.modules.candidates.router import router as candidates_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.interviews.router import router as interviews_router
from app.modules.jobs.router import router as jobs_router
from app.modules.matching.router import router as matching_router
from app.modules.notifications.router import router as notifications_router
from app.modules.resumes.router import router as resumes_router
from app.modules.scheduling.router import router as scheduling_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(jobs_router, prefix="/jobs", tags=["jobs"])
api_router.include_router(candidates_router, prefix="/candidates", tags=["candidates"])
api_router.include_router(applications_router, prefix="/applications", tags=["applications"])
api_router.include_router(resumes_router, prefix="/resumes", tags=["resumes"])
api_router.include_router(matching_router, prefix="/matching", tags=["matching"])
api_router.include_router(scheduling_router, prefix="/scheduling", tags=["scheduling"])
api_router.include_router(interviews_router, prefix="/interviews", tags=["interviews"])
api_router.include_router(approvals_router, prefix="/approvals", tags=["approvals"])
api_router.include_router(notifications_router, prefix="/notifications", tags=["notifications"])
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
