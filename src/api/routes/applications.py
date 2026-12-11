import re
from pathlib import Path
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel, ConfigDict

from src.config.database import get_db
from src.models.application import Application
from src.models.job import Job

router = APIRouter(
    prefix="/applications",
    tags=["applications"],
)


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    job_id: int
    company_name: str
    role_title: str
    status: str
    resume_path: Optional[str] = None
    failure_reason: Optional[str] = None
    manual_application_url: Optional[str] = None
    applied_at: Optional[datetime] = None


@router.get("/{user_id}", response_model=List[ApplicationResponse])
def get_user_applications(
    user_id: int,
    status: Optional[str] = Query(
        None, description="Filter by status (e.g., applied, needs_action, failed)"
    ),
    skip: int = Query(0, ge=0, description="Pagination skip"),
    limit: int = Query(50, ge=1, le=100, description="Pagination limit"),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Application, Job)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.user_id == user_id)
    )

    if status:
        query = query.filter(Application.status == status)

    query = query.order_by(Application.created_at.desc(), Application.id.desc())

    results = query.offset(skip).limit(limit).all()

    response = []
    for app, job in results:
        app_dict = {
            "id": app.id,
            "user_id": app.user_id,
            "job_id": app.job_id,
            "company_name": job.company_name,
            "role_title": job.role_title,
            "status": app.status,
            "resume_path": app.resume_path,
            "failure_reason": app.failure_reason,
            "applied_at": app.applied_at,
        }

        # Include manual application URL for needs_action
        if app.status == "needs_action":
            app_dict["manual_application_url"] = job.application_url

        response.append(ApplicationResponse(**app_dict))

    return response


@router.get("/{user_id}/counts")
def application_counts(user_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(Application.status, func.count(Application.id))
        .filter_by(user_id=user_id)
        .group_by(Application.status)
        .all()
    )
    by_status = dict(rows)
    return {"total": sum(by_status.values()), "by_status": by_status}


def _sanitize_resume_filename(
    company_name: str, role_title: str, version: Optional[int] = None
) -> str:
    """Build a filesystem/header-safe filename for the resume PDF.

    Content-Disposition filenames must be single-line ASCII — replace any
    character outside ``[A-Za-z0-9._-]`` with an underscore and collapse
    runs, falling back to ``resume.pdf`` if nothing usable remains.

    When a resume_version is available the filename follows the library
    convention ``{Company}_{Role}_v{N}.pdf``; otherwise it degrades to ``{Company}_{Role}_resume.pdf``.
    """
    company = (company_name or "").strip()
    role = (role_title or "").strip()
    if not company and not role:
        return "resume.pdf"

    raw = f"{company or 'company'}_{role or 'role'}"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", raw)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_.-")
    if not cleaned:
        return "resume.pdf"

    suffix = f"_v{int(version)}" if version else "_resume"
    return f"{cleaned}{suffix}.pdf"


def _resume_file(stored_path: str) -> Path:
    return Path(__file__).resolve().parents[3] / stored_path


@router.post("/{user_id}/{job_id}/resume")
def prepare_resume(user_id: int, job_id: int, db: Session = Depends(get_db)):
    from src.pipelines.pdf_generator import PDFGenerator
    from src.pipelines.resume_generator import ResumeTailoringEngine

    row = (
        db.query(Application)
        .filter_by(user_id=user_id, job_id=job_id)
        .with_for_update()
        .first()
    )
    if row is None:
        raise HTTPException(404, "Application not found.")
    if row.resume_path and _resume_file(row.resume_path).is_file():
        return {"version": row.resume_version}
    if row.status not in {"confirmed", "resume_pending"}:
        raise HTTPException(409, "Confirm this role in the weekly plan first.")
    content = ResumeTailoringEngine(db).tailor(user_id, job_id)
    PDFGenerator(db, web_layout=True).generate(user_id, job_id, content)
    return {"version": row.resume_version}


@router.head("/{user_id}/{job_id}/resume", include_in_schema=False)
@router.get("/{user_id}/{job_id}/resume")
def get_application_resume(
    user_id: int,
    job_id: int,
    db: Session = Depends(get_db),
):
    """Serve the generated PDF resume for a user's application.

    Returns the PDF inline so the frontend can embed it in an iframe.

    Raises:
        HTTPException 404: If no application row exists, no resume has
            been generated yet (resume_path is null/empty), or the file
            no longer exists on disk.
    """
    row = (
        db.query(Application, Job)
        .join(Job, Application.job_id == Job.id)
        .filter(
            Application.user_id == user_id,
            Application.job_id == job_id,
        )
        .first()
    )

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Application not found for this user and job.",
        )

    app, job = row

    if not app.resume_path:
        raise HTTPException(
            status_code=404,
            detail="Resume not yet generated for this application.",
        )

    # The PDF generator stores resume_path relative to the project root (e.g.
    # "data/resumes/1/5_resume_v1.pdf"). Anchor it to the project root
    # (src/api/routes/..x4) rather than the process CWD so the route works
    # no matter where uvicorn is launched from.
    pdf_path = _resume_file(app.resume_path)

    if not pdf_path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "Resume file not found on disk. It may have been moved " "or deleted."
            ),
        )

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=_sanitize_resume_filename(
            job.company_name, job.role_title, app.resume_version
        ),
        content_disposition_type="inline",
    )


@router.get("/{user_id}/resumes")
def get_user_resumes(user_id: int, db: Session = Depends(get_db)):
    """List the current resume for each application that references a PDF.

    An existing profile can have an empty library. An unknown user ID returns
    404. Clients build the download URL from the user and job IDs.
    """
    rows = (
        db.query(Application, Job)
        .join(Job, Application.job_id == Job.id)
        .filter(
            Application.user_id == user_id,
            Application.resume_path.isnot(None),
            Application.resume_path != "",
        )
        .order_by(Application.created_at.desc())
        .all()
    )

    if not rows:
        # Check the user actually exists so a typo'd id gets a 404 rather
        # than a confusing empty list.
        from src.models.user import User

        user_exists = db.query(User).filter(User.id == user_id).first()
        if user_exists is None:
            raise HTTPException(
                status_code=404,
                detail="User not found.",
            )

    return [
        {
            "job_id": app.job_id,
            "company_name": job.company_name,
            "role_title": job.role_title,
            "resume_version": app.resume_version,
            "created_at": app.created_at,
        }
        for app, job in rows
    ]
