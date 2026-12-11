"""Build missing interview guide sections from an application's local data."""

import json

from sqlalchemy.orm import Session

from src.agents.prep_guide_agent import (
    MockQuestionGenerator,
    PrepGuideAgent,
    ResourceFinder,
)
from src.models import Application, Job, PrepGuide, User


def parse_json(raw):
    try:
        return json.loads(raw) if raw else None
    except (ValueError, TypeError):
        return None


def question_bank(raw):
    """Normalize older guides and keep the first occurrence of each prompt."""
    entries = parse_json(raw)
    bank = {}
    for item in entries if isinstance(entries, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("question"), str):
            continue
        prompt = item["question"].strip()
        category = item.get("category")
        if prompt:
            bank.setdefault(
                prompt,
                category if isinstance(category, str) and category else "general",
            )
    return bank


def ensure_guide(db: Session, application: Application) -> PrepGuide:
    """Caller holds the application row lock and commits the whole operation."""
    job = db.get(Job, application.job_id)
    guide = (
        db.query(PrepGuide)
        .filter_by(application_id=application.id)
        .order_by(PrepGuide.id)
        .first()
    )
    if guide is None:
        guide = PrepGuide(
            application_id=application.id,
            company_name=job.company_name,
            role_title=job.role_title,
        )
        db.add(guide)

    agent = PrepGuideAgent()
    rounds = parse_json(guide.interview_rounds)
    if not isinstance(rounds, dict) or not isinstance(rounds.get("rounds"), list):
        rounds = agent.predict_rounds(job.jd_text, listing_type=job.listing_type)
        guide.interview_rounds = json.dumps(rounds)

    topics = parse_json(guide.topics_to_prepare)
    if not isinstance(topics, dict) or not isinstance(topics.get("gaps"), list):
        profile = db.get(User, application.user_id).master_profile or {}
        skills = profile.get("skills", []) if isinstance(profile, dict) else []
        required = [
            s.strip() for s in (job.skills_required or "").split(",") if s.strip()
        ]
        topics = agent.analyze_topics(
            (
                [s for s in skills if isinstance(s, str)]
                if isinstance(skills, list)
                else []
            ),
            required,
            [],
        )
        guide.topics_to_prepare = json.dumps(topics)

    if not isinstance(parse_json(guide.resources), dict):
        finder = ResourceFinder(offline=True)
        guide.resources = json.dumps(
            {s: finder.get_resources(s) for s in topics["gaps"] if isinstance(s, str)}
        )

    if not question_bank(guide.mock_questions):
        generator = MockQuestionGenerator()
        types = [r.get("type") for r in rounds["rounds"] if isinstance(r, dict)]
        context = f"{job.jd_text}\n{job.skills_required or ''}"
        focus = next(
            (s for s in topics["gaps"] if isinstance(s, str) and s.strip()),
            job.role_title,
        )
        questions = generator.generate(
            context, job.company_name, job.listing_type, types, fallback_topic=focus
        )
        if not questions:
            questions = generator.generate(
                context,
                job.company_name,
                job.listing_type,
                ["hr"],
                fallback_topic=focus,
            )
        guide.mock_questions = json.dumps(questions)
    return guide
