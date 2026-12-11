"""Profile-owned study desk, public judge accounts and workbook provisioning."""

import time

import requests
from fastapi import APIRouter, HTTPException, Query
from google.auth.exceptions import GoogleAuthError
from pydantic import BaseModel, ConfigDict, Field

from src.api.identity import Database, require_grant
from src.api.routes.workspace import profile
from src.config.settings import get_settings
from src.models import CodingProfile, StudyNote, WorkspaceAgent
from src.study import platforms, resources
from src.study.platforms import Platform
from src.workspace.google import GoogleWorkspace

router = APIRouter(prefix="/study/{user_id}", tags=["study"])


class Handle(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    handle: str = Field(min_length=1, max_length=64)


class Note(BaseModel):
    content: str = Field(max_length=12000)


def valid_topic(topic):
    if topic not in resources.TOPICS:
        raise HTTPException(404, "Study topic not found.")


@router.get("")
def desk(user_id: int, db: Database, topic: str = "arrays", history: bool = False):
    valid_topic(topic)
    profile(db, user_id)
    profiles = db.query(CodingProfile).filter_by(user_id=user_id).all()
    accounts = {p.platform: p for p in profiles}
    connections = []
    for platform, (name, coverage) in platforms.PLATFORMS.items():
        p = accounts.get(platform)
        connections.append(
            {
                "platform": platform,
                "name": name,
                "coverage": coverage,
                "handle": p.handle if p else None,
                "count": len(p.solved) if p else 0,
                "synced_at": p.synced_at if p else None,
                "has_more": bool(p and p.has_more),
                "solved": (p.solved if history else p.solved[:10]) if p else [],
            }
        )
    note = db.get(StudyNote, (user_id, topic))
    agent = db.get(WorkspaceAgent, user_id)
    return {
        "connections": connections,
        "topics": {k: v[0] for k, v in resources.TOPICS.items()},
        "questions": resources.questions(topic, profiles),
        "note": note.content if note else "",
        "workbook": agent.spreadsheet_id if agent else None,
    }


@router.get("/connections/{platform}")
def solved_page(
    user_id: int, platform: Platform, db: Database, offset: int = Query(0, ge=0)
):
    row = db.get(CodingProfile, (user_id, platform))
    if row is None:
        raise HTTPException(404, "Coding connection not found.")
    return {"items": row.solved[offset : offset + 50], "synced_at": row.synced_at}


@router.put("/connections/{platform}")
def synchronize(user_id: int, platform: Platform, body: Handle, db: Database):
    profile(db, user_id, lock=True)
    row = db.get(CodingProfile, (user_id, platform))
    same_handle = row and row.handle == body.handle
    now = int(time.time())
    if same_handle and not row.has_more and now - row.synced_at < 5:
        return {"count": len(row.solved), "synced_at": row.synced_at}
    cursor = row.cursor if same_handle else 0
    # Replay the AtCoder archive once for handles imported before dates were stored.
    if (
        same_handle
        and platform == "atcoder"
        and any("solved_at" not in r for r in row.solved)
    ):
        cursor = 0
    items, cursor, more = platforms.fetch(platform, body.handle, cursor)
    known = {r["key"]: r for r in row.solved} if same_handle else {}
    for item in items:
        previous = known.get(item["key"], {})
        dates = [
            date for date in (previous.get("solved_at"), item.get("solved_at")) if date
        ]
        merged = {**item, "solved_at": min(dates) if dates else None}
        days = [d for d in (previous.get("solved_day"), item.get("solved_day")) if d]
        if days:
            merged["solved_day"] = min(days)
        known[item["key"]] = merged
    # Null marks older entries still awaiting a dated submission during backfill.
    solves = [{"solved_at": None, **item} for item in known.values()]
    if not row:
        row = CodingProfile(user_id=user_id, platform=platform)
        db.add(row)
    row.handle, row.solved, row.cursor, row.has_more, row.synced_at = (
        body.handle,
        solves,
        cursor,
        int(more),
        now,
    )
    db.commit()
    return {"count": len(known), "synced_at": now}


@router.delete("/connections/{platform}")
def remove(user_id: int, platform: Platform, db: Database):
    profile(db, user_id, lock=True)
    db.query(CodingProfile).filter_by(user_id=user_id, platform=platform).delete()
    db.commit()
    return {"disconnected": platform}


@router.put("/notes/{topic}")
def note(user_id: int, topic: str, body: Note, db: Database):
    valid_topic(topic)
    profile(db, user_id, lock=True)
    db.merge(StudyNote(user_id=user_id, topic=topic, content=body.content))
    db.commit()
    return {"saved": True}


@router.get("/videos/{topic}")
def videos(user_id: int, topic: str, db: Database):
    valid_topic(topic)
    profile(db, user_id)
    return resources.videos(topic)


@router.post("/workbook")
def workbook(user_id: int, db: Database):
    if get_settings().AUTH_MODE != "google":
        raise HTTPException(409, "Choose an existing workbook in Workspace.")
    user = profile(db, user_id, lock=True)
    credentials = require_grant(db, user_id, "files")
    agent = db.get(WorkspaceAgent, user_id, with_for_update=True)
    if agent and agent.spreadsheet_id:
        return {"id": agent.spreadsheet_id}
    google = GoogleWorkspace(user, credentials)
    url = "https://www.googleapis.com/drive/v3/files"
    marker = str(user_id)
    try:
        # Recover a previous successful create if the browser lost the response.
        previous = google.request(
            "GET",
            url,
            params={
                "q": f"trashed = false and mimeType = 'application/vnd.google-apps.spreadsheet' and appProperties has {{ key='camrityWorkspace' and value='{marker}' }}",
                "fields": "files(id)",
                "pageSize": 1,
            },
        )["files"]
        file = (
            previous[0]
            if previous
            else google.request(
                "POST",
                url,
                params={"fields": "id"},
                json={
                    "name": "Camrity · Preparation workbook",
                    "mimeType": "application/vnd.google-apps.spreadsheet",
                    "appProperties": {"camrityWorkspace": marker},
                },
            )
        )
    except (GoogleAuthError, requests.RequestException) as exc:
        raise HTTPException(
            502,
            "Google Drive could not open a workbook. Check the connection and retry.",
        ) from exc
    finally:
        google.http.close()
    if not agent:
        agent = WorkspaceAgent(user_id=user_id)
        db.add(agent)
    agent.spreadsheet_id, agent.sync_requested = file["id"], True
    db.commit()
    return {"id": file["id"]}
