"""Read or generate an application's interview preparation guide."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.models.application import Application
from src.models.job import Job
from src.models.prep_guide import PrepGuide
from src.pipelines.interview_prep import ensure_guide, parse_json

router = APIRouter(
    prefix="/prep-guide",
    tags=["prep-guide"],
)


def lock_application(db: Session, application_id: int) -> Application:
    application = db.get(Application, application_id, with_for_update=True)
    if application is None:
        raise HTTPException(404, "Application not found.")
    return application


class PrepGuideResponse(BaseModel):
    id: int
    application_id: int
    company_name: str
    role_title: str
    interview_rounds: Optional[Dict[str, Any]] = None
    topics_to_prepare: Optional[Dict[str, List[str]]] = None
    resources: Optional[Dict[str, List[Dict[str, str]]]] = None
    mock_questions: Optional[List[Dict[str, str]]] = None
    company_intel: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None


@router.get("/{application_id}", response_model=PrepGuideResponse)
def get_prep_guide(application_id: int, db: Session = Depends(get_db)):
    """Return the full prep guide for an application.

    Raises:
        HTTPException 404: if no PrepGuide row exists for this
            application_id (guide not generated yet).
    """
    row = (
        db.query(PrepGuide, Application, Job)
        .join(Application, PrepGuide.application_id == Application.id)
        .join(Job, Application.job_id == Job.id)
        .filter(PrepGuide.application_id == application_id)
        .order_by(PrepGuide.id)
        .first()
    )

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Prep guide not ready yet for this application.",
        )

    guide, application, job = row

    # Prefer the Job row for display context; fall back to the guide's own
    # stored copies (company_intel_agent may create rows with role_title="").
    company = job.company_name if job and job.company_name else guide.company_name
    role = job.role_title if job and job.role_title else guide.role_title

    return PrepGuideResponse(
        id=guide.id,
        application_id=guide.application_id,
        company_name=company or "",
        role_title=role or "",
        interview_rounds=parse_json(guide.interview_rounds),
        topics_to_prepare=parse_json(guide.topics_to_prepare),
        resources=parse_json(guide.resources),
        mock_questions=parse_json(guide.mock_questions),
        company_intel=parse_json(guide.company_intel),
        created_at=guide.created_at,
    )


@router.put("/{application_id}", response_model=PrepGuideResponse)
def generate_prep_guide(application_id: int, db: Session = Depends(get_db)):
    """Generate missing sections locally, keeping an existing guide and its intel."""
    application = lock_application(db, application_id)
    ensure_guide(db, application)
    db.commit()
    return get_prep_guide(application_id, db)
