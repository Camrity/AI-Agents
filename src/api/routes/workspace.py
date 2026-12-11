"""Manage a local profile's preparation workbook and recruiting mail assistant."""

import re
import time
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from src.api.identity import require_grant
from src.config.database import get_db
from src.models import Application, Job, MailUpdate, User, WorkspaceAgent
from src.workspace.pairing import paired, pairing_path

router = APIRouter(prefix="/workspace/{user_id}", tags=["preparation workspace"])
Database = Annotated[Session, Depends(get_db)]


Key = Annotated[
    str | None, Depends(APIKeyHeader(name="X-Camrity-Workspace-Key", auto_error=False))
]


def require_pairing(user_id: int, key: Key, request: Request):
    if getattr(request.state, "user_id", None) != user_id and not paired(user_id, key):
        raise HTTPException(
            403, "Pair this browser with the profile's Google workspace."
        )


class Preferences(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(default="Scout", min_length=1, max_length=60)
    mail_enabled: bool = False
    ack_sender: EmailStr | None = None
    spreadsheet_id: str = ""
    auto_sync: bool = False

    @field_validator("spreadsheet_id")
    @classmethod
    def workbook(cls, value):
        if value:
            found = re.fullmatch(
                r"(?:https://docs\.google\.com/spreadsheets/d/)?([\w-]{10,160})(?:/[^\s]*)?",
                value,
                re.ASCII,
            )
            if not found:
                raise ValueError("Enter a Google Sheets URL or spreadsheet ID.")
            return found[1]
        return ""


class Reply(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=5000)


def profile(db, user_id, lock=False):
    user = db.get(User, user_id, with_for_update=lock)
    if user is None:
        raise HTTPException(404, "Profile not found.")
    return user


def settings_view(agent, user_id):
    return {
        "name": agent.name if agent else "Scout",
        "mail_enabled": bool(agent and agent.mail_enabled),
        "ack_sender": agent.ack_sender if agent else "",
        "spreadsheet_id": agent.spreadsheet_id if agent else "",
        "auto_sync": bool(agent and agent.auto_sync),
        "sync_requested": bool(agent and agent.sync_requested),
        "sheet_synced_at": agent.sheet_synced_at if agent else None,
        "mail_cursor": agent.mail_cursor if agent else None,
        "sheet_error": agent.sheet_error if agent else None,
        "mail_error": agent.mail_error if agent else None,
        "paired": True,
        "credentials_present": pairing_path(user_id).is_file(),
    }


@router.get("")
def get_workspace(user_id: int, db: Database, key: Key, request: Request):
    profile(db, user_id)
    if getattr(request.state, "user_id", None) != user_id and not paired(user_id, key):
        return {"paired": False, "credentials_present": pairing_path(user_id).is_file()}
    return settings_view(db.get(WorkspaceAgent, user_id), user_id)


@router.put("", dependencies=[Depends(require_pairing)])
def configure(user_id: int, body: Preferences, db: Database):
    profile(db, user_id, lock=True)
    if body.auto_sync:
        require_grant(db, user_id, "files")
    if body.mail_enabled:
        require_grant(db, user_id, "mail")
    if body.auto_sync and not body.spreadsheet_id:
        raise HTTPException(422, "Choose a workbook for automatic sync.")
    agent = db.get(WorkspaceAgent, user_id, with_for_update=True)
    if not agent:
        agent = WorkspaceAgent(user_id=user_id)
        db.add(agent)
    if body.spreadsheet_id != agent.spreadsheet_id:
        agent.sheet_synced_at = agent.sheet_error = None
        agent.sync_requested = False
    sender = str(body.ack_sender or "").casefold()
    if sender != agent.ack_sender or (body.mail_enabled and not agent.mail_enabled):
        agent.ack_since = int(time.time()) if sender else None
    if sender != agent.ack_sender or not body.mail_enabled:
        db.query(MailUpdate).filter_by(
            user_id=user_id, reply_state="auto_queued"
        ).update({"reply_state": "review"})
    if not body.mail_enabled:
        db.query(MailUpdate).filter_by(user_id=user_id, reply_state="queued").update(
            {"reply_state": "review"}
        )
    if body.mail_enabled and not agent.mail_enabled:
        agent.mail_cursor = int(time.time()) - 86400
    agent.name, agent.mail_enabled, agent.ack_sender = (
        body.name,
        body.mail_enabled,
        sender,
    )
    agent.spreadsheet_id, agent.auto_sync = body.spreadsheet_id, body.auto_sync
    db.commit()
    return settings_view(agent, user_id)


@router.post("/sync", status_code=202, dependencies=[Depends(require_pairing)])
def queue_sync(user_id: int, db: Database, body: dict):
    require_grant(db, user_id, "files")
    agent = db.get(WorkspaceAgent, user_id, with_for_update=True)
    if not agent or not agent.spreadsheet_id:
        raise HTTPException(409, "Save a workbook first.")
    agent.sync_requested = True
    db.commit()
    return {"queued": True}


@router.get("/updates", dependencies=[Depends(require_pairing)])
def updates(
    user_id: int,
    db: Database,
    before: int | None = None,
    limit: int = Query(25, ge=1, le=100),
):
    user = profile(db, user_id)
    query = (
        db.query(MailUpdate, Job)
        .join(Application, Application.id == MailUpdate.application_id)
        .join(Job, Job.id == Application.job_id)
        .filter(MailUpdate.user_id == user_id)
    )
    if before:
        query = query.filter(MailUpdate.id < before)
    rows = query.order_by(MailUpdate.id.desc()).limit(limit + 1).all()
    return {
        "items": [
            {
                "id": u.id,
                "application_id": u.application_id,
                "company": j.company_name,
                "role": j.role_title,
                "subject": u.subject,
                "gmail_url": f"https://mail.google.com/mail/?authuser={quote(user.email, safe='')}#all/{quote(u.thread_id, safe='')}",
                "kind": u.kind,
                "received_at": u.received_at,
                "recipient": u.recipient,
                "seen": u.seen,
                "reply_state": u.reply_state,
                "reply_text": u.reply_text,
            }
            for u, j in rows[:limit]
        ],
        "next_before": rows[limit - 1][0].id if len(rows) > limit else None,
        "unread": db.query(MailUpdate.id)
        .filter_by(user_id=user_id, seen=False)
        .count(),
    }


def owned_update(db, user_id, update_id):
    item = (
        db.query(MailUpdate)
        .filter_by(user_id=user_id, id=update_id)
        .with_for_update()
        .first()
    )
    if not item:
        raise HTTPException(404, "Update not found.")
    return item


@router.put("/updates/{update_id}/seen", dependencies=[Depends(require_pairing)])
def mark_read(user_id: int, update_id: int, db: Database):
    owned_update(db, user_id, update_id).seen = True
    db.commit()
    return {"seen": True}


@router.put(
    "/updates/{update_id}/reply",
    status_code=202,
    dependencies=[Depends(require_pairing)],
)
def queue_reply(user_id: int, update_id: int, body: Reply, db: Database):
    agent = db.get(WorkspaceAgent, user_id, with_for_update=True)
    if not agent or not agent.mail_enabled:
        raise HTTPException(409, "Enable the mail agent first.")
    item = owned_update(db, user_id, update_id)
    if item.reply_state == "queued" and item.reply_text == body.text:
        return {"queued": True}
    if item.reply_state != "review":
        raise HTTPException(
            409,
            "This message has no reply awaiting review. Refresh its delivery status.",
        )
    item.reply_text, item.reply_state, item.seen = body.text, "queued", True
    db.commit()
    return {"queued": True}
