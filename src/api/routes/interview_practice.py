"""Resumable interview rehearsal, scoped to one application."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.api.routes.prep_guide import lock_application
from src.config.database import get_db
from src.models import Application
from src.models.prep_guide import PracticeQuestion
from src.pipelines.interview_prep import ensure_guide, question_bank

router = APIRouter(
    prefix="/prep-guide/{application_id}/practice", tags=["interview practice"]
)
Rating = Literal["revisit", "confident"]
Database = Annotated[Session, Depends(get_db)]
PositiveNumber = Annotated[int, Path(ge=1)]
ROUND_SIZE = 3
PROBES = {
    "behavioral": "What was the situation, what did you personally do, and what changed?",
    "technical": "What assumptions did you make, and how would you verify your answer?",
    "design": "Which alternative did you consider, and when would you choose it?",
}


class SelfReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: Rating


class Question(BaseModel):
    position: int
    question: str
    category: str
    follow_up: str
    rating: Rating | None


class PracticeRound(BaseModel):
    application_id: int
    round_number: int
    next_position: int | None
    questions: list[Question]


def round_view(rows):
    return PracticeRound(
        application_id=rows[0].application_id,
        round_number=rows[0].round_number,
        next_position=next((q.position for q in rows if q.rating is None), None),
        questions=[
            Question(
                position=q.position,
                question=q.question,
                category=q.category,
                rating=q.rating,
                follow_up=PROBES.get(
                    q.category, "What concrete example supports your answer?"
                ),
            )
            for q in rows
        ],
    )


def round_rows(db, application_id, number):
    return (
        db.query(PracticeQuestion)
        .filter_by(application_id=application_id, round_number=number)
        .order_by(PracticeQuestion.position)
        .all()
    )


def latest_number(db, application_id):
    return (
        db.query(func.max(PracticeQuestion.round_number))
        .filter_by(application_id=application_id)
        .scalar()
        or 0
    )


def select_questions(db, application_id, bank):
    """Prefer the latest revisit rating, then unseen prompts, then confident ones.

    Within a group, give the least recently practiced prompt the first turn.
    The original guide order breaks ties.
    """
    history = (
        db.query(
            PracticeQuestion.question,
            PracticeQuestion.rating,
            func.max(PracticeQuestion.round_number),
        )
        .filter_by(application_id=application_id)
        .filter(PracticeQuestion.rating.isnot(None))
        .group_by(PracticeQuestion.question, PracticeQuestion.rating)
    )
    # SQL returns the last round for each (prompt, rating). A later rating supersedes an earlier one.
    latest = {}
    for prompt, rating, number in history:
        if prompt not in latest or number > latest[prompt][0]:
            latest[prompt] = (number, rating)

    def priority(prompt):
        number, rating = latest.get(prompt, (0, None))
        return {"revisit": 0, None: 1, "confident": 2}[rating], number

    return sorted(bank, key=priority)[:ROUND_SIZE]


@router.get("", response_model=PracticeRound | None)
def current_round(application_id: int, db: Database):
    """Return the latest round, or null when rehearsal has never started."""
    if db.get(Application, application_id) is None:
        raise HTTPException(404, "Application not found.")
    rows = round_rows(db, application_id, latest_number(db, application_id))
    return round_view(rows) if rows else None


@router.put("/{round_number}", response_model=PracticeRound)
def start_round(application_id: int, round_number: PositiveNumber, db: Database):
    """Start the next round or reopen an existing numbered round."""
    application = lock_application(db, application_id)
    rows = round_rows(db, application_id, round_number)
    if rows:
        return round_view(rows)
    latest = latest_number(db, application_id)
    if round_number != latest + 1:
        raise HTTPException(409, f"The next round number is {latest + 1}.")
    if latest and any(q.rating is None for q in round_rows(db, application_id, latest)):
        raise HTTPException(409, "Finish the current round first.")

    guide = ensure_guide(db, application)
    bank = question_bank(guide.mock_questions)
    rows = [
        PracticeQuestion(
            application_id=application_id,
            round_number=round_number,
            position=position,
            question=prompt,
            category=bank[prompt],
        )
        for position, prompt in enumerate(select_questions(db, application_id, bank), 1)
    ]
    db.add_all(rows)
    result = round_view(rows)
    db.commit()
    return result


@router.put("/{round_number}/answers/{position}", response_model=PracticeRound)
def review_answer(
    application_id: int,
    round_number: PositiveNumber,
    position: PositiveNumber,
    review: SelfReview,
    db: Database,
):
    """Record the candidate's self-rating for the next unanswered question."""
    lock_application(db, application_id)
    rows = round_rows(db, application_id, round_number)
    if position > len(rows):
        raise HTTPException(404, "Practice question not found.")
    question = rows[position - 1]
    # A client may retry after the commit if it lost the response. Reuse the saved rating.
    if question.rating == review.rating:
        return round_view(rows)
    if question.rating is not None:
        raise HTTPException(409, "This answer already has a different rating.")
    if any(q.rating is None for q in rows[: position - 1]):
        raise HTTPException(409, "Review the questions in order.")
    question.rating = review.rating
    result = round_view(rows)
    db.commit()
    return result
