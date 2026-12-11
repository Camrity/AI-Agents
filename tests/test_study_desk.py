"""Exercise account isolation and the study workflow with deterministic provider responses."""

from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import auth, study
from src.config.database import SessionLocal, get_db
from src.config.settings import get_settings
from src.models import GoogleAccount, User
from src.study import platforms, resources
from src.workspace.sheets import study_requests


@pytest.fixture
def web(monkeypatch):
    cfg = get_settings()
    for name, value in {
        "AUTH_MODE": "google",
        "GOOGLE_WEB_CLIENT_ID": "testing",
        "GOOGLE_WEB_CLIENT_SECRET": "testing",
        "GOOGLE_TOKEN_KEY": Fernet.generate_key().decode(),
        "YOUTUBE_API_KEY": None,
    }.items():
        monkeypatch.setattr(cfg, name, value)
    monkeypatch.delitem(app.dependency_overrides, get_db, raising=False)
    with TestClient(app, follow_redirects=False) as client:
        client.headers["Origin"] = cfg.FRONTEND_ORIGIN
        email = f"test-{uuid4()}@gmail.com"

        def consent(feature="login", wrong_state=False, subject=None, scope=None):
            response = client.get("/auth/google/start", params={"feature": feature})
            args = parse_qs(urlsplit(response.headers["location"]).query)
            assert args["code_challenge_method"] == ["S256"]
            assert set(args["scope"][0].split()) == {
                "openid",
                "email",
                "profile",
                *auth.PERMISSIONS[feature],
            }
            provider = Mock(
                return_value=(
                    {
                        "scope": args["scope"][0] if scope is None else scope,
                        "refresh_token": "private-refresh",
                    },
                    {
                        "nonce": args["nonce"][0],
                        "email_verified": True,
                        "email": email,
                        "sub": subject or email,
                        "name": "Alex",
                    },
                )
            )
            monkeypatch.setattr(auth, "exchange", provider)
            response = client.get(
                "/auth/google/callback",
                params={
                    "code": "provider-code",
                    "state": "bad" if wrong_state else args["state"][0],
                },
            )
            assert response.status_code == 303
            if wrong_state:
                provider.assert_not_called()
            return response.headers["location"]

        yield client, consent, email
    with SessionLocal.begin() as db:
        db.query(User).filter_by(email=email).delete()


def test_browser_session_permissions_and_existing_routes(web, monkeypatch):
    client, consent, email = web
    assert client.get("/profile/1").status_code == 401
    assert client.get("/auth/google/start?feature=files").status_code == 401
    assert consent(wrong_state=True).endswith("connection=failed")
    assert client.get("/auth/session").json()["user"] is None
    assert consent().endswith("/study")
    account = client.get("/auth/session").json()
    uid = account["user"]["id"]
    assert account["grants"] == {"files": False, "mail": False}
    assert client.get(f"/workspace/{uid}").json()["paired"]
    assert client.get(f"/applications/{uid+1}").status_code == 404
    assert client.get("/prep-guide/999999999").status_code == 404
    assert (
        client.put(
            f"/study/{uid}/notes/arrays",
            headers={"Origin": "https://another.example"},
            json={"content": "other"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/profile",
            json={"name": "New name", "mode": "job", "email": "different@example.org"},
        ).json()["email"]
        == email
    )
    assert client.post(f"/study/{uid}/workbook").status_code == 409
    assert consent("files", subject="different").endswith("connection=failed")
    assert consent("files", scope="openid").endswith("connection=failed")
    assert consent("files").endswith("/study")
    assert client.get("/auth/session").json()["grants"] == {
        "files": True,
        "mail": False,
    }
    with SessionLocal() as db:
        assert "private-refresh" not in db.get(GoogleAccount, uid).files
    google = Mock()
    google.request.side_effect = [{"files": []}, {"id": "file_abcdefgh"}]
    monkeypatch.setattr(study, "GoogleWorkspace", lambda *args: google)
    for _ in range(2):
        assert client.post(f"/study/{uid}/workbook").json() == {"id": "file_abcdefgh"}
    assert google.request.call_count == 2
    assert consent("mail").endswith("/study")
    assert not client.get(f"/workspace/{uid}").json()["mail_enabled"]
    assert client.delete("/auth/grants/files").status_code == 200
    assert client.get("/auth/session").json()["grants"] == {
        "files": False,
        "mail": True,
    }
    assert not client.get(f"/workspace/{uid}").json()["sync_requested"]
    assert client.post("/auth/logout").status_code == 200
    assert client.get(f"/study/{uid}").status_code == 401


def test_public_solve_import_notes_and_recommendations(web, monkeypatch):
    client, consent, _ = web
    consent()
    uid = client.get("/auth/session").json()["user"]["id"]
    base = f"/study/{uid}"
    mock = Mock()
    mock.json.return_value = {
        "data": {
            "matchedUser": {"username": "alex"},
            "recentAcSubmissionList": [
                {"title": "Two Sum", "titleSlug": "two-sum", "timestamp": str(ts)}
                for ts in (1710000000, 1720000000)
            ],
        }
    }
    monkeypatch.setattr(platforms.requests, "post", lambda *args, **kwargs: mock)
    monkeypatch.setattr(platforms, "reserve", lambda _: None)
    url = base + "/connections/leetcode"
    assert client.put(url, json={"handle": "alex"}).json()["count"] == 1
    desk = client.get(base).json()
    assert desk["connections"][0]["solved"][0]["url"].endswith("/two-sum/")
    assert desk["connections"][0]["solved"][0]["solved_at"] == 1710000000
    assert client.get(url).json()["items"] == desk["connections"][0]["solved"]
    assert client.get(url + "?offset=1").json()["items"] == []
    assert not any(q["key"] == "two-sum" for q in desk["questions"])
    mock.json.return_value = {"data": {"matchedUser": None}}
    assert client.put(url, json={"handle": "missing"}).status_code == 404
    assert client.get(base).json()["connections"][0]["handle"] == "alex"
    assert (
        client.put(base + "/notes/arrays", json={"content": "=1+1"}).status_code == 200
    )
    assert client.get(base).json()["note"] == "=1+1"
    assert client.get(base + "?topic=graphs").json()["note"] == ""
    assert client.get(base + "/videos/graphs").json()["items"][
        0
    ] == resources.featured_lesson("graphs")
    assert client.delete(url).status_code == 200
    assert any(q["key"] == "two-sum" for q in client.get(base).json()["questions"])


def test_codeforces_and_atcoder_acceptance(monkeypatch):
    response = Mock()
    get = Mock(return_value=response)
    monkeypatch.setattr(platforms.requests, "get", get)
    item = {"contestId": 231, "index": "A", "name": "Team"}
    response.json.return_value = {
        "status": "OK",
        "result": [
            {"verdict": "WRONG_ANSWER", "problem": item},
            {"verdict": "OK", "problem": item, "creationTimeSeconds": 1700000000},
        ],
    }
    found, _, _ = platforms.fetch("codeforces", "alex", 0)
    assert [r["key"] for r in found] == ["231/A"]
    assert found[0]["solved_at"] == 1700000000
    response.json.return_value = [
        {"epoch_second": 32, "result": "WA"},
        {"epoch_second": 40, "result": "AC", "contest_id": "dp", "problem_id": "dp_a"},
    ]
    found, cursor, more = platforms.fetch("atcoder", "alex", 30)
    assert get.call_args.kwargs["params"]["from_second"] == 30
    assert found[0]["solved_at"] == 40
    assert (found[0]["key"], cursor, more) == ("dp/dp_a", 40, False)


def test_sheet_ownership_and_literal_notes():
    commands = study_requests({}, "owner", [["Arrays", "=1+1", "q", "v"]], {17})
    assert commands[-1]["updateCells"]["rows"][1]["values"][1] == {
        "userEnteredValue": {"stringValue": "=1+1"}
    }
    tab = {"properties": {"title": "Camrity Study", "sheetId": 18}}
    with pytest.raises(ValueError):
        study_requests({"sheets": [tab]}, "owner", [], set())
    tab["developerMetadata"] = [
        {"metadataKey": "camrity.study.owner", "metadataValue": "owner"}
    ]
    assert len(study_requests({"sheets": [tab]}, "owner", [], set())) == 1


def test_youtube_cache_and_quota_fallback(monkeypatch):
    monkeypatch.setattr(get_settings(), "YOUTUBE_API_KEY", "mock-api-key")
    monkeypatch.setattr(resources, "_cache", {})
    request = Mock()
    request.return_value.json.return_value = {
        "items": [
            {
                "id": {"videoId": "s4DPM8ct1pI"},
                "snippet": {"title": "Arrays &amp; Search", "channelTitle": "Channel"},
            }
        ]
    }
    monkeypatch.setattr(resources.requests, "get", request)
    assert resources.videos("search")["items"][0]["title"] == "Arrays & Search"
    assert resources.videos("search")["source"] == "YouTube search"
    assert request.call_count == 1
    request.side_effect = resources.requests.Timeout()
    assert resources.videos("graphs")["items"] == [resources.featured_lesson("graphs")]


def test_gfg_public_import_preserves_reported_calendar_date(monkeypatch):
    response = Mock()
    response.json.return_value = {
        "status": "success",
        "result": {
            "easy": {
                "12": {
                    "pname": "DFS of Graph",
                    "slug": "dfs-of-graph",
                    "user_subtime": "2025-12-05 15:25:51",
                }
            }
        },
    }
    monkeypatch.setattr(platforms.requests, "post", lambda *args, **kwargs: response)
    monkeypatch.setattr(platforms, "reserve", lambda _: None)
    [item], _, more = platforms.fetch("gfg", "sample", 0)
    assert item["solved_day"] == "2025-12-05"
    assert item["url"] == "https://www.geeksforgeeks.org/problems/dfs-of-graph/1"
    assert not more
