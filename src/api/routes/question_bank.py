"""Search the imported LeetCode company collection."""

import re
from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import func

from src.api.identity import Database
from src.models.study import CompanyQuestion, InterviewQuestion

router = APIRouter(prefix="/question-bank", tags=["study"])


@router.get("/filters")
def filters(db: Database):
    return {
        "companies": [
            value
            for value, in db.query(CompanyQuestion.company)
            .distinct()
            .order_by(CompanyQuestion.company)
        ],
        "company_counts": dict(
            db.query(
                CompanyQuestion.company,
                func.count(func.distinct(CompanyQuestion.question_id)),
            )
            .group_by(CompanyQuestion.company)
            .all()
        ),
        "periods": [
            value
            for value, in db.query(CompanyQuestion.period)
            .distinct()
            .order_by(CompanyQuestion.period)
        ],
        "questions": db.query(InterviewQuestion).count(),
    }


@router.get("")
def search(
    db: Database,
    company: str = "",
    period: str = "",
    difficulty: str = "",
    search: str = Query("", max_length=180),
    sort: Literal["frequency", "acceptance", "title"] = "frequency",
    offset: int = Query(0, ge=0),
):
    entries = db.query(CompanyQuestion, InterviewQuestion).join(InterviewQuestion)
    if company:
        entries = entries.filter(CompanyQuestion.company == company)
    if period:
        entries = entries.filter(CompanyQuestion.period == period)
    if difficulty:
        entries = entries.filter(InterviewQuestion.difficulty == difficulty)
    term = search.strip()
    question_number = re.fullmatch(r"#([0-9]{1,10})", term)
    if question_number:
        entries = entries.filter(InterviewQuestion.id == int(question_number[1]))
    elif term:
        entries = entries.filter(
            InterviewQuestion.title.icontains(term, autoescape=True)
        )
    rows = (
        entries.order_by(
            {
                "frequency": CompanyQuestion.frequency.desc(),
                "acceptance": CompanyQuestion.acceptance.desc(),
                "title": InterviewQuestion.title.asc(),
            }[sort],
            CompanyQuestion.company,
            CompanyQuestion.question_id,
            CompanyQuestion.period,
        )
        .offset(offset)
        .limit(30)
    )
    return {
        "total": entries.count(),
        "items": [
            {
                "company": e.company,
                "period": e.period,
                "id": q.id,
                "title": q.title,
                "difficulty": q.difficulty,
                "frequency": float(e.frequency),
                "acceptance": float(e.acceptance),
                "url": f"https://leetcode.com/problems/{q.slug}/",
            }
            for e, q in rows
        ],
    }
