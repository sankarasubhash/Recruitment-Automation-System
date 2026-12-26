"""Resume endpoints: upload (PDF/DOCX), view, delete."""

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.modules.resumes import service
from app.modules.resumes.schemas import ResumeDetail, ResumeRead
from app.schemas.common import APIResponse

router = APIRouter()


@router.post("/upload", response_model=APIResponse[ResumeRead], status_code=status.HTTP_201_CREATED)
def upload_resume(
    candidate_id: int = Form(..., gt=0),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    resume = service.upload_resume(db, candidate_id, file)
    msg = "Resume uploaded and parsed." if resume.parse_status == "PARSED" else (
        "Resume uploaded, but its text could not be read."
    )
    return APIResponse(success=True, message=msg, data=resume)


@router.get("/{resume_id}", response_model=APIResponse[ResumeDetail])
def get_resume(resume_id: int, db: Session = Depends(get_db)):
    return APIResponse(success=True, message="OK", data=service.get_resume(db, resume_id))


@router.get("/{resume_id}/download")
def download_resume(resume_id: int, db: Session = Depends(get_db)):
    # TODO(auth): only the owner candidate or recruiters should download.
    data, filename, content_type = service.read_resume_file(db, resume_id)
    safe = filename.replace('"', "").replace("\r", "").replace("\n", "")
    return Response(
        content=data,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{safe}"'},
    )
