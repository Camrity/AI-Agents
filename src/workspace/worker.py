"""Poll opted-in profiles. Run one pass with python -m src.workspace.worker --once."""

import argparse
import logging
import time

from requests import HTTPError

from src.api.identity import require_grant
from src.config.database import SessionLocal
from src.study.resources import TOPICS, featured_lesson, questions
from src.models import (
    CodingProfile,
    StudyNote,
    Application,
    Job,
    MailUpdate,
    User,
    WorkspaceAgent,
)
from src.workspace.google import GoogleWorkspace
from src.workspace.mail import notification
from src.workspace.sheets import publish

log = logging.getLogger(__name__)


def jobs_for(db, user_id):
    return (
        db.query(Application.id, Job.company_name, Job.role_title, Application.status)
        .join(Job, Application.job_id == Job.id)
        .filter(Application.user_id == user_id)
        .order_by(Application.id)
        .all()
    )


def sync_mail(db, agent, google, now):
    since = agent.mail_cursor or now - 86400
    until = min(now, since + 86400)
    jobs = jobs_for(db, agent.user_id)
    known = set()
    matched = []
    for gmail_id in google.inbox(since - 60, until):
        if gmail_id in known:
            continue
        known.add(gmail_id)
        if (
            db.query(MailUpdate.id)
            .filter_by(user_id=agent.user_id, message_id=gmail_id)
            .first()
        ):
            continue
        try:
            message = google.message(gmail_id)
        except HTTPError as exc:
            if exc.response.status_code == 404:  # Deleted between listing and fetching.
                continue
            raise
        allowed_sender = (
            agent.ack_sender
            if int(message["internalDate"]) // 1000 > (agent.ack_since or now)
            else ""
        )
        values = notification(message, jobs, google.email, allowed_sender)
        if values:
            matched.append(values)
    for values in sorted(
        matched, key=lambda row: (row["received_at"], row["message_id"])
    ):
        db.add(MailUpdate(user_id=agent.user_id, **values))
    agent.mail_cursor = until
    agent.mail_error = None


def sync_sheet(db, agent, google, now):
    updates = (
        db.query(MailUpdate.application_id, MailUpdate.kind)
        .filter_by(user_id=agent.user_id)
        .order_by(MailUpdate.received_at, MailUpdate.id)
    )
    latest = dict(updates.all())
    rows = [
        [job.id, job.company_name, job.role_title, job.status, latest.get(job.id, "")]
        for job in jobs_for(db, agent.user_id)
    ]
    notes = {
        item.topic: item.content
        for item in db.query(StudyNote).filter_by(user_id=agent.user_id)
    }
    profiles = db.query(CodingProfile).filter_by(user_id=agent.user_id).all()
    study = [
        [
            title,
            notes.get(topic, ""),
            "\n".join(q["url"] for q in questions(topic, profiles)),
            featured_lesson(topic)["url"],
        ]
        for topic, (title, _) in TOPICS.items()
    ]
    publish(
        google,
        agent.spreadsheet_id,
        str(agent.user_id) + ":" + google.email.casefold(),
        rows,
        study,
    )
    agent.sheet_synced_at = now
    agent.sheet_error = None
    agent.sync_requested = False


def send_one(db, agent, google):
    item = (
        db.query(MailUpdate)
        .filter(
            MailUpdate.user_id == agent.user_id,
            MailUpdate.reply_state.in_(["queued", "auto_queued"]),
        )
        .order_by(MailUpdate.id)
        .first()
    )
    if not item:
        return False
    if item.reply_state == "auto_queued":
        # A second receipt request in a thread already answered by Camrity needs human review.
        previous = (
            db.query(MailUpdate.id)
            .filter_by(user_id=agent.user_id, thread_id=item.thread_id)
            .filter(MailUpdate.reply_state.in_(["sent", "check_sent"]))
            .first()
        )
        if item.recipient != agent.ack_sender or previous:
            item.reply_state = "review"
            db.commit()
            return True
    # Commit the claim before contacting Gmail. A lost response requires checking Sent,
    # since a second POST could deliver a duplicate. Another worker cannot reclaim this item.
    item.reply_state = "check_sent"
    db.commit()
    google.send(item)
    item.reply_state = "sent"
    db.commit()
    return True


def failure_message(exc):
    if isinstance(exc, FileNotFoundError):
        return "Connect this profile's Google account with the setup command."
    if isinstance(exc, HTTPError):
        return f"Google returned HTTP {exc.response.status_code}. Check account access and enabled APIs."
    if isinstance(exc, ValueError) and str(exc).startswith(
        (
            "Choose a workbook",
            "Rename the existing Camrity Study tab",
            "Connect the Google account",
        )
    ):
        return str(exc)
    return "Google connection failed. Check the worker connection and account authorization."


def run_profile(user_id, task, factory=SessionLocal, provider=GoogleWorkspace):
    with factory() as db:
        try:
            agent = (
                db.query(WorkspaceAgent)
                .filter_by(user_id=user_id)
                .with_for_update(skip_locked=True)
                .first()
            )
            if agent is None:
                return False
            now = int(time.time())
            if task == "sheet":
                if not agent.spreadsheet_id or not (
                    agent.sync_requested
                    or (agent.auto_sync and now - (agent.sheet_synced_at or 0) >= 300)
                ):
                    return False
            elif not agent.mail_enabled:
                return False
            if (
                task == "reply"
                and not db.query(MailUpdate.id)
                .filter(
                    MailUpdate.user_id == user_id,
                    MailUpdate.reply_state.in_(["queued", "auto_queued"]),
                )
                .first()
            ):
                return False
            user = db.get(User, user_id)
            if provider is GoogleWorkspace:
                credentials = require_grant(
                    db, user_id, "files" if task == "sheet" else "mail"
                )
                google = provider(user, credentials=credentials)
            else:
                google = provider(user)
            try:
                if task == "mail":
                    sync_mail(db, agent, google, now)
                elif task == "sheet":
                    sync_sheet(db, agent, google, now)
                else:
                    return send_one(db, agent, google)
                db.commit()
            finally:
                google.http.close()
        # Keep a provider failure local to this profile and operation.
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            log.warning("Profile %s %s failed (%s)", user_id, task, type(exc).__name__)
            agent = db.get(WorkspaceAgent, user_id)
            if agent:
                setattr(
                    agent,
                    "sheet_error" if task == "sheet" else "mail_error",
                    failure_message(exc),
                )
                db.commit()
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    while True:
        with SessionLocal() as db:
            ids = [row.user_id for row in db.query(WorkspaceAgent.user_id)]
        for uid in ids:
            run_profile(uid, "mail")
            for _ in range(10):
                if not run_profile(uid, "reply"):
                    break
            run_profile(uid, "sheet")
        if args.once:
            return
        time.sleep(60)


if __name__ == "__main__":
    main()
