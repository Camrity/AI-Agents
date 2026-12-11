from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.api.routes.question_bank import search
from src.models.study import CompanyQuestion, InterviewQuestion


def test_number_lookup_is_exact_and_respects_company_filters():
    engine = create_engine("sqlite://")
    InterviewQuestion.__table__.create(engine)
    CompanyQuestion.__table__.create(engine)
    with Session(engine) as db:
        for number, title in [(1, "Two Sum"), (10, "Two lists")]:
            db.add(
                InterviewQuestion(
                    id=number, title=title, slug=f"item-{number}", difficulty="Easy"
                )
            )
            db.add(
                CompanyQuestion(
                    company="acme",
                    period="all",
                    question_id=number,
                    acceptance=50,
                    frequency=80,
                )
            )
        db.flush()
        result = search(db, search=" #1 ", company="acme", offset=0)
        assert [item["id"] for item in result["items"]] == [1]
        assert result["items"][0]["url"] == "https://leetcode.com/problems/item-1/"
        assert search(db, search="#1", company="other", offset=0)["total"] == 0
        assert search(db, search="two", offset=0)["total"] == 2
