"""
Camrity — Weekly Plan API Routes

Endpoints for managing the weekly application plan:
- GET    /weekly-plan/{user_id}   — Fetch or generate the current plan
- POST   /weekly-plan/{user_id}/confirm — Confirm the plan (the safety gate)
- POST   /weekly-plan/{user_id}/swap    — Swap a job in the plan
"""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.config.database import SessionLocal
from src.models.application import Application
from src.models.user import User
from src.pipelines.quota_selector import QuotaSelector, _current_week_monday

router = APIRouter(prefix="/weekly-plan", tags=["weekly-plan"])


class JobSkillEvidence(BaseModel):
    job_id: int
    company_name: str
    role_title: str
    skill_gaps: list[str] | None


class SkillEvidenceSnapshot(BaseModel):
    user_id: int
    jobs: list[JobSkillEvidence]


def _recorded_gaps(application, job):
    """Return [] for a recorded full match and None when the radar lacks usable evidence."""
    if (
        not job.skills_required
        or not job.skills_required.strip()
        or not application.skill_gaps
    ):
        return None
    try:
        gaps = json.loads(application.skill_gaps)
    except (TypeError, ValueError):
        return None
    if isinstance(gaps, list) and all(isinstance(g, str) and g.strip() for g in gaps):
        return gaps
    return None


@router.post("/{user_id}/score")
def refresh_matches(user_id: int):
    from src.pipelines.match_scorer import MatchScorer

    with SessionLocal() as db:
        if db.get(User, user_id, with_for_update=True) is None:
            raise HTTPException(404, "Profile not found.")
        scorer = MatchScorer(db=db)
        matches = scorer.score_all_jobs(user_id)
        scorer.save_results(user_id, matches)
        return {"scored": len(matches)}


@router.get("/{user_id}/skill-evidence", response_model=SkillEvidenceSnapshot)
def get_skill_evidence(user_id: int):
    """Read scored pending jobs and eligible entries in the current weekly plan."""
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Profile not found.")
        jobs = {}
        for application, job in QuotaSelector(db=db).eligible_job_rows(
            user, include_current_plan=True
        ):
            if job.id in jobs or application.match_score is None:
                continue
            jobs[job.id] = JobSkillEvidence(
                job_id=job.id,
                company_name=job.company_name,
                role_title=job.role_title,
                skill_gaps=_recorded_gaps(application, job),
            )
        return SkillEvidenceSnapshot(user_id=user_id, jobs=list(jobs.values()))


# ------------------------------------------------------------------ #
# GET /weekly-plan/{user_id}/alternatives  —  READ-ONLY
# ------------------------------------------------------------------ #
# The frontend's "add the next ranked alternative" flow needs to know
# which scored jobs are available to swap in. The swap endpoint requires
# an explicit add_job_id from the client, so this endpoint exposes the
# candidate pool: applications scored for the user (status="pending")
# that are NOT currently planned this cycle, ordered by rank.
# ------------------------------------------------------------------ #


@router.get("/{user_id}/alternatives")
def get_plan_alternatives(user_id: int):
    """List scored jobs available to swap into the weekly plan.

    READ-ONLY. Returns pending scored applications that are not already
    part of the current cycle's plan, best rank first.

    Args:
        user_id: Database ID of the user.

    Returns:
        Dict with user_id, cycle_start, alternatives (standard plan dict
        shape) and total_count.
    """
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

        cycle_monday = _current_week_monday()

        alternatives = QuotaSelector(db=db).eligible_pending_applications(user)

        return {
            "user_id": user_id,
            "cycle_start": str(cycle_monday),
            "alternatives": QuotaSelector._applications_to_dicts(alternatives, db),
            "total_count": len(alternatives),
        }

    finally:
        db.close()


@router.get("/{user_id}")
def get_weekly_plan(
    user_id: int,
    page: Optional[int] = Query(
        None, ge=1, description="Page number for individual mode"
    ),
):
    """Fetch the current plan, creating it on first access when matches exist.

    Individual mode returns one entry per page. Batch mode returns all entries.
    """
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

        cycle_monday = _current_week_monday()

        plan = QuotaSelector(db=db).generate_weekly_plan(user_id)
        individual_mode = user.confirmation_mode in {"individual", "per_application"}

        if not plan:
            return {
                "user_id": user_id,
                "cycle_start": str(cycle_monday),
                "confirmation_mode": "individual" if individual_mode else "batch",
                "applications": [],
                "total_count": 0,
            }

        if individual_mode:
            page = page or 1
            page_size = 1
            total = len(plan)
            total_pages = max(1, (total + page_size - 1) // page_size)

            if page > total_pages:
                raise HTTPException(
                    status_code=404,
                    detail=f"Page {page} exceeds total pages ({total_pages}).",
                )

            start = (page - 1) * page_size
            end = start + page_size
            page_items = plan[start:end]

            return {
                "user_id": user_id,
                "cycle_start": str(cycle_monday),
                "confirmation_mode": "individual",
                "applications": page_items,
                "total_count": total,
                "page": page,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_previous": page > 1,
            }

        return {
            "user_id": user_id,
            "cycle_start": str(cycle_monday),
            "confirmation_mode": "batch",
            "applications": plan,
            "total_count": len(plan),
        }

    finally:
        db.close()


# ------------------------------------------------------------------ #
# POST /weekly-plan/{user_id}/confirm
# ------------------------------------------------------------------ #


class ConfirmRequestModel(BaseModel):
    confirmed_job_ids: list[int]
    removed_job_ids: list[int] = Field(default_factory=list)


@router.post("/{user_id}/confirm")
def confirm_weekly_plan(user_id: int, body: ConfirmRequestModel):
    """Confirm the weekly plan.

    Confirmed jobs are marked as ready for resume generation.
    Accepts a list of job IDs to confirm and a list to remove.
    """
    if not body.confirmed_job_ids:
        raise HTTPException(
            status_code=400,
            detail="confirmed_job_ids must not be empty. "
            "At least one job must be confirmed.",
        )

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

        # Validate all confirmed_job_ids belong to the current plan
        cycle_monday = _current_week_monday()

        planned_job_ids = {
            row[0]
            for row in db.query(Application.job_id)
            .filter(
                Application.user_id == user_id,
                Application.status == "planned",
                Application.cycle_start_date == cycle_monday,
            )
            .all()
        }

        unknown_ids = set(body.confirmed_job_ids) - planned_job_ids
        if unknown_ids:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Job IDs {sorted(unknown_ids)} are not in the current "
                    f"weekly plan for user {user_id}."
                ),
            )

        selector = QuotaSelector(db=db)
        result = selector.confirm_plan(
            user_id=user_id,
            confirmed_job_ids=body.confirmed_job_ids,
            removed_job_ids=body.removed_job_ids,
        )

        return result

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


# ------------------------------------------------------------------ #
# POST /weekly-plan/{user_id}/swap
# ------------------------------------------------------------------ #


class SwapRequestModel(BaseModel):
    remove_job_id: int
    add_job_id: int


@router.post("/{user_id}/swap")
def swap_plan_job(user_id: int, body: SwapRequestModel):
    """Swap one planned job for another from the scored list."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

        selector = QuotaSelector(db=db)
        updated_plan = selector.swap_job(
            user_id=user_id,
            remove_job_id=body.remove_job_id,
            add_job_id=body.add_job_id,
        )

        return {
            "user_id": user_id,
            "cycle_start": str(_current_week_monday()),
            "applications": updated_plan,
            "total_count": len(updated_plan),
            "message": (
                f"Swapped out job {body.remove_job_id} for job {body.add_job_id}."
            ),
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()
