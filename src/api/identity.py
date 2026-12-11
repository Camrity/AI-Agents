"""Authentication shared by every private router when web sign-in is enabled."""

import hashlib
import json
import time
from typing import Annotated

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request
from google.oauth2.credentials import Credentials
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.config.settings import get_settings
from src.models import Application, GoogleAccount, LoginSession

Database = Annotated[Session, Depends(get_db)]
SESSION = "camrity_session"
PREFIX = "https://www.googleapis.com/auth/"
PERMISSIONS = {
    "login": [],
    "files": [PREFIX + "drive.file", PREFIX + "spreadsheets"],
    "mail": [PREFIX + "gmail.readonly", PREFIX + "gmail.send"],
}


def encryption():
    cfg = get_settings()
    if not (
        cfg.GOOGLE_TOKEN_KEY
        and cfg.GOOGLE_WEB_CLIENT_ID
        and cfg.GOOGLE_WEB_CLIENT_SECRET
    ):
        raise HTTPException(503, "Google sign-in configuration is incomplete.")
    try:
        return Fernet(cfg.GOOGLE_TOKEN_KEY.encode())
    except ValueError as exc:
        raise HTTPException(
            503, "Google credential encryption is misconfigured."
        ) from exc


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def session_for(request, db):
    cookie = request.cookies.get(SESSION)
    session = db.get(LoginSession, digest(cookie)) if cookie else None
    return session if session and session.expires_at > time.time() else None


def protect(request: Request, db: Database):
    cfg = get_settings()
    if cfg.AUTH_MODE == "local":
        return
    session = session_for(request, db)
    if not session:
        raise HTTPException(401, "Sign in with Google to continue.")
    if (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and request.headers.get("origin") != cfg.FRONTEND_ORIGIN
    ):
        raise HTTPException(403, "This action requires the signed-in dashboard.")
    uid = session.user_id
    path = request.path_params
    if "user_id" in path and str(uid) != str(path["user_id"]):
        raise HTTPException(404, "Profile not found.")
    if "application_id" in path:
        app_id = str(path["application_id"])
        if (
            not app_id.isascii()
            or not app_id.isdigit()
            or len(app_id) > 10
            or not db.query(Application.id)
            .filter_by(id=int(app_id), user_id=uid)
            .first()
        ):
            raise HTTPException(404, "Application not found.")
    request.state.user_id = uid


def grant_credentials(account, feature):
    encrypted = getattr(account, feature, None)
    if not encrypted:
        raise HTTPException(409, "Connect Google permissions for this feature first.")
    cfg = get_settings()
    try:
        raw = json.loads(encryption().decrypt(encrypted.encode()))
    except InvalidToken as exc:
        raise HTTPException(409, "Reconnect this Google permission.") from exc
    return Credentials(
        None,
        refresh_token=raw["refresh_token"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cfg.GOOGLE_WEB_CLIENT_ID,
        client_secret=cfg.GOOGLE_WEB_CLIENT_SECRET,
    )


def require_grant(db, user_id, feature):
    if get_settings().AUTH_MODE == "google":
        return grant_credentials(db.get(GoogleAccount, user_id), feature)
