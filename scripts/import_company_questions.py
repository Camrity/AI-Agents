"""Import the company CSV files from a local snehasishroy repository checkout."""

import argparse
import csv
import re
from decimal import Decimal
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from src.config.database import SessionLocal
from src.models.study import CompanyQuestion, InterviewQuestion


def percentage(raw):
    if not raw.endswith("%"):
        raise ValueError(f"Expected a percentage, found {raw!r}")
    value = Decimal(raw[:-1])
    if not 0 <= value <= 100:
        raise ValueError(f"Percentage out of range: {raw!r}")
    return value


def read_collection(root):
    questions, entries = {}, {}
    for path in sorted(root.glob("*/*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                match = re.fullmatch(
                    r"https://leetcode\.com/problems/([a-z0-9-]+)/?", row["URL"]
                )
                if not match:
                    raise ValueError(f"Invalid LeetCode link in {path}")
                qid = int(row["ID"])
                question = {
                    "id": qid,
                    "slug": match[1],
                    "title": row["Title"],
                    "difficulty": row["Difficulty"],
                }
                if questions.setdefault(qid, question) != question:
                    raise ValueError(f"Conflicting metadata for question {qid}")
                key = (path.parent.name, path.stem, qid)
                entry = {
                    "company": key[0],
                    "period": key[1],
                    "question_id": qid,
                    "acceptance": percentage(row["Acceptance %"]),
                    "frequency": percentage(row["Frequency %"]),
                }
                if entries.setdefault(key, entry) != entry:
                    raise ValueError(
                        f"Conflicting company entry in {path} for question {qid}"
                    )
    if not entries:
        raise ValueError("No company CSV records found")
    return list(questions.values()), list(entries.values())


def upsert(db, model, rows, fields):
    for start in range(0, len(rows), 1000):
        stmt = insert(model).values(rows[start : start + 1000])
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=list(model.__table__.primary_key),
                set_={field: stmt.excluded[field] for field in fields},
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the CSVs and report counts without writing to the database.",
    )
    args = parser.parse_args()
    questions, entries = read_collection(args.checkout)
    if args.dry_run:
        companies = {entry["company"] for entry in entries}
        print(
            f"Questions: {len(questions):,} | Companies: {len(companies):,} | Company/window entries: {len(entries):,}"
        )
        return
    with SessionLocal.begin() as db:
        upsert(db, InterviewQuestion, questions, ["title", "slug", "difficulty"])
        upsert(db, CompanyQuestion, entries, ["acceptance", "frequency"])
    print(
        f"Imported {len(questions):,} questions and {len(entries):,} company/window entries."
    )


if __name__ == "__main__":
    main()
