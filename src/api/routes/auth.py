"""Browser-based Google sign-in and incremental consent."""

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode

import requests
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, MultipleResultsFound

from src.api.identity import (
    PERMISSIONS,
    SESSION,
    Database,
    digest,
    encryption,
    protect,
    session_for,
)
from src.config.settings import get_settings
from src.models import GoogleAccount, LoginSession, MailUpdate, User, WorkspaceAgent

router = APIRouter(prefix="/auth", tags=["account"])
FLOW = "camrity_oauth"
WEEK = 7 * 86400


def cookie(response, name, value, seconds, path="/"):
    response.set_cookie(
        name,
        value,
        max_age=seconds,
        path=path,
        httponly=True,
        samesite="lax",
        secure=get_settings().GOOGLE_CALLBACK_URL.startswith("https://"),
    )


@router.get("/session")
def whoami(request: Request, db: Database):
    cfg = get_settings()
    if cfg.AUTH_MODE == "local":
        return {"mode": "local", "user": None}
    session = session_for(request, db)
    if not session:
        return {"mode": "google", "user": None}
    user = db.get(User, session.user_id)
    account = db.get(GoogleAccount, user.id)
    return {
        "mode": "google",
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "mode": user.mode.value,
            "weekly_quota": user.weekly_quota,
            "profile": {
                k: (user.master_profile or {}).get(k)
                for k in ("skills", "target_roles", "preferred_locations")
            },
        },
        "grants": {"files": bool(account.files), "mail": bool(account.mail)},
    }


@router.get("/google/start")
def start(request: Request, db: Database, feature: str = "login"):
    cfg = get_settings()
    if cfg.AUTH_MODE != "google" or feature not in PERMISSIONS:
        raise HTTPException(400, "Google web sign-in is unavailable.")
    box = encryption()
    session = session_for(request, db)
    if feature != "login" and not session:
        raise HTTPException(401, "Sign in first.")
    verifier = secrets.token_urlsafe(48)
    flow = {
        "state": secrets.token_urlsafe(32),
        "nonce": secrets.token_urlsafe(32),
        "verifier": verifier,
        "feature": feature,
        "session": session.digest if session and feature != "login" else None,
    }
    args = {
        "client_id": cfg.GOOGLE_WEB_CLIENT_ID,
        "redirect_uri": cfg.GOOGLE_CALLBACK_URL,
        "response_type": "code",
        "scope": " ".join(["openid", "email", "profile", *PERMISSIONS[feature]]),
        "state": flow["state"],
        "nonce": flow["nonce"],
        "code_challenge": base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()
        )
        .decode()
        .rstrip("="),
        "code_challenge_method": "S256",
    }
    if feature != "login":
        args.update(
            access_type="offline",
            prompt="consent",
            login_hint=db.get(User, session.user_id).email,
        )
    response = RedirectResponse(
        "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(args), 303
    )
    cookie(
        response,
        FLOW,
        box.encrypt(json.dumps(flow).encode()).decode(),
        600,
        "/auth/google",
    )
    return response


def exchange(code, verifier):
    cfg = get_settings()
    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": cfg.GOOGLE_CALLBACK_URL,
            "client_id": cfg.GOOGLE_WEB_CLIENT_ID,
            "client_secret": cfg.GOOGLE_WEB_CLIENT_SECRET,
            "code_verifier": verifier,
        },
        timeout=15,
    )
    response.raise_for_status()
    tokens = response.json()
    claims = id_token.verify_oauth2_token(
        tokens["id_token"], GoogleRequest(), cfg.GOOGLE_WEB_CLIENT_ID
    )
    return tokens, claims


@router.get("/google/callback")
def callback(request: Request, db: Database, state: str = "", code: str = ""):
    cfg = get_settings()
    if cfg.AUTH_MODE != "google":
        raise HTTPException(400, "Google sign-in is disabled.")
    response = RedirectResponse(cfg.FRONTEND_ORIGIN + "/study", 303)
    response.delete_cookie(FLOW, path="/auth/google")
    try:
        flow = json.loads(
            encryption().decrypt(request.cookies.get(FLOW, "").encode(), ttl=600)
        )
        if not code or not secrets.compare_digest(flow["state"], state):
            raise ValueError("Invalid consent state")
        tokens, claims = exchange(code, flow["verifier"])
        if (
            claims.get("nonce") != flow["nonce"]
            or claims.get("email_verified") is not True
        ):
            raise ValueError("Unverified identity")
        feature = flow["feature"]
        subject, email = claims["sub"], claims["email"].casefold()
        account = db.query(GoogleAccount).filter_by(subject=subject).first()
        session = session_for(request, db)
        if feature == "login":
            if not account:
                user = (
                    db.query(User)
                    .filter(func.lower(User.email) == email)
                    .with_for_update()
                    .one_or_none()
                )
                if user and (
                    db.get(GoogleAccount, user.id)
                    or not (email.endswith("@gmail.com") or claims.get("hd"))
                ):
                    raise ValueError(
                        "Existing profile requires administrator-assisted linking"
                    )
                if not user:
                    user = User(
                        name=claims.get("name") or email, email=email, mode="job"
                    )
                    db.add(user)
                    db.flush()
                # A local workspace might already have a mail rule. Let the verified owner
                # explicitly enable it before the first web grant can reach the worker.
                agent = db.get(WorkspaceAgent, user.id, with_for_update=True)
                if agent:
                    agent.mail_enabled = agent.auto_sync = agent.sync_requested = False
                    agent.ack_sender = ""
                    db.query(MailUpdate).filter(
                        MailUpdate.user_id == user.id,
                        MailUpdate.reply_state.in_(["queued", "auto_queued"]),
                    ).update({"reply_state": "review"})
                account = GoogleAccount(user_id=user.id, subject=subject)
                db.add(account)
            if session:
                db.delete(session)
            key = secrets.token_urlsafe(40)
            db.query(LoginSession).filter(
                LoginSession.expires_at <= int(time.time())
            ).delete(synchronize_session=False)
            db.add(
                LoginSession(
                    digest=digest(key),
                    user_id=account.user_id,
                    expires_at=int(time.time()) + WEEK,
                )
            )
            db.commit()
            cookie(response, SESSION, key, WEEK)
        else:
            if (
                not session
                or session.digest != flow["session"]
                or not account
                or account.user_id != session.user_id
            ):
                raise ValueError("Account changed during consent")
            if not set(PERMISSIONS[feature]).issubset(
                tokens.get("scope", "").split()
            ) or not tokens.get("refresh_token"):
                raise ValueError("Incomplete consent")
            setattr(
                account,
                feature,
                encryption()
                .encrypt(
                    json.dumps({"refresh_token": tokens["refresh_token"]}).encode()
                )
                .decode(),
            )
            db.commit()
    except (
        InvalidToken,
        KeyError,
        ValueError,
        requests.RequestException,
        IntegrityError,
        GoogleAuthError,
        MultipleResultsFound,
    ):
        db.rollback()
        # Never put Google's response, authorization code or token in a redirect.
        response.headers["location"] = cfg.FRONTEND_ORIGIN + "/study?connection=failed"
    return response


@router.post("/logout")
def logout(request: Request, db: Database):
    if request.headers.get("origin") != get_settings().FRONTEND_ORIGIN:
        raise HTTPException(403, "Use the dashboard to sign out.")
    session = session_for(request, db)
    if session:
        db.delete(session)
        db.commit()
    response = JSONResponse({"signed_out": True})
    response.delete_cookie(SESSION)
    return response


@router.delete("/grants/{feature}", dependencies=[Depends(protect)])
def disconnect(feature: str, request: Request, db: Database):
    if get_settings().AUTH_MODE != "google" or feature not in {"files", "mail"}:
        raise HTTPException(404, "Connection not found.")
    uid = request.state.user_id
    db.get(User, uid, with_for_update=True)
    agent = db.get(WorkspaceAgent, uid, with_for_update=True)
    account = db.get(GoogleAccount, uid, with_for_update=True)
    setattr(account, feature, None)
    if agent and feature == "files":
        agent.auto_sync = agent.sync_requested = False
    if agent and feature == "mail":
        agent.mail_enabled = False
        db.query(MailUpdate).filter(
            MailUpdate.user_id == uid,
            MailUpdate.reply_state.in_(["queued", "auto_queued"]),
        ).update({"reply_state": "review"})
    db.commit()
    return {"disconnected": feature}
