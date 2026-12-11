"""Exercise the real API and PostgreSQL transactions with a local Google test double."""

import base64
from concurrent.futures import ThreadPoolExecutor
from email import message_from_bytes
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.config.database import SessionLocal, get_db
from src.models import Application, Job, User
from src.workspace.google import GoogleWorkspace
from src.workspace.mail import ACK, notification
from src.workspace.pairing import issue_key
from src.workspace.sheets import MARKER, sheet_requests
from src.workspace.worker import run_profile


def message():
    headers = {
        "From": "hiring@example.org",
        "Message-ID": "<one@example.org>",
        "Subject": "Example Labs interview",
        "Authentication-Results": "mx.google.com; dmarc=pass header.from=example.org",
    }
    return {
        "id": "one",
        "threadId": "thread",
        "labelIds": ["INBOX"],
        "internalDate": "100000",
        "snippet": "Please confirm receipt.",
        "payload": {"headers": [{"name": k, "value": v} for k, v in headers.items()]},
    }


def test_mail_matching_and_acknowledgement_boundaries():
    jobs = [SimpleNamespace(id=12, company_name="Example Labs", role_title="Architect")]
    msg = message()

    def detect():
        return notification(msg, jobs, "me@example.org", "hiring@example.org")

    assert detect()["reply_state"] == "auto_queued"
    msg["snippet"] = "Please confirm receipt of this message to accept the contract."
    assert detect()["reply_state"] == "review"
    msg["snippet"] = "Please confirm receipt."
    msg["payload"]["headers"][-1][
        "value"
    ] = "mx.google.com; dmarc=fail header.from=example.org"
    assert detect()["reply_state"] == "review"
    msg["payload"]["headers"].append(
        {"name": "Reply-To", "value": "another@example.org"}
    )
    assert detect()["recipient"] == "another@example.org"
    jobs.append(
        SimpleNamespace(id=13, company_name="Example Labs", role_title="Engineer")
    )
    assert detect() is None
    msg["snippet"] = "Engineer. Please confirm receipt."
    assert detect()["application_id"] == 13
    msg["labelIds"].append("SENT")
    assert detect() is None


def test_workbook_initialization_and_refresh_preserve_user_tabs():
    jobs = [[42, "=unsafe()", "Engineer", "applied", "interview"]]
    initial = sheet_requests({"sheets": []}, "owner", jobs)
    assert [
        r["addSheet"]["properties"]["title"] for r in initial if "addSheet" in r
    ] == ["Camrity Jobs", "Camrity Prep"]
    saved = {
        "properties": {
            "sheetId": 10,
            "title": "Renamed tracker",
            "gridProperties": {"rowCount": 1000},
        },
        "developerMetadata": [{"metadataKey": MARKER, "metadataValue": "owner"}],
    }
    refresh = sheet_requests({"sheets": [saved]}, "owner", jobs)
    assert len(refresh) == 1
    update = refresh[0]["updateCells"]
    assert update["fields"] == "userEnteredValue"
    assert update["range"] == {
        "sheetId": 10,
        "startRowIndex": 1,
        "startColumnIndex": 0,
        "endColumnIndex": 5,
    }
    assert update["rows"][0]["values"][1] == {
        "userEnteredValue": {"stringValue": "=unsafe()"}
    }
    with pytest.raises(ValueError, match="free Camrity"):
        sheet_requests(
            {"sheets": [{"properties": {"sheetId": 1, "title": "Camrity Prep"}}]},
            "owner",
            [],
        )


@pytest.fixture
def workspace(monkeypatch, tmp_path):
    monkeypatch.setenv("CAMRITY_GOOGLE_TOKENS", str(tmp_path))
    monkeypatch.delitem(app.dependency_overrides, get_db, raising=False)
    with SessionLocal.begin() as db:
        user = User(name="Example", email=f"{uuid4()}@example.org", mode="job")
        job = Job(
            company_name="Example Labs",
            role_title="Architect",
            jd_text="Example",
            application_url="https://example.org",
            source="test",
            listing_type="job",
        )
        db.add_all([user, job])
        db.flush()
        application = Application(user_id=user.id, job_id=job.id, status="applied")
        db.add(application)
        db.flush()
        ids = user.id, job.id, application.id
    try:
        yield ids
    finally:
        with SessionLocal.begin() as db:
            db.query(Application).filter_by(id=ids[2]).delete()
            db.query(User).filter_by(id=ids[0]).delete()
            db.query(Job).filter_by(id=ids[1]).delete()


@pytest.mark.parametrize("lost_send", [False, True])
def test_poll_review_delivery_and_sheet_sync(workspace, lost_send):
    user_id, _, app_id = workspace
    url = f"/workspace/{user_id}"
    google = Mock()
    google.email = "candidate@example.org"
    google.inbox.return_value = ["one", "one"]
    google.message.return_value = message()
    google.request.return_value = {"sheets": []}

    def run(task):
        return run_profile(user_id, task, provider=lambda _user: google)

    with TestClient(app) as client:
        assert client.get(url).json()["paired"] is False
        assert client.put(url, json={"mail_enabled": True}).status_code == 403
        assert client.get(url + "/updates").status_code == 403
        client.headers["X-Camrity-Workspace-Key"] = issue_key(user_id)
        assert not client.get(url).json()["mail_enabled"]
        r = client.put(
            url,
            json={
                "name": "Rowan",
                "mail_enabled": True,
                "spreadsheet_id": "https://docs.google.com/spreadsheets/d/sheet_id_12345/edit",
            },
        )
        assert r.status_code == 200 and r.json()["name"] == "Rowan"
        run("mail")
        run("mail")
        updates = client.get(url + "/updates").json()
        assert updates["unread"] == len(updates["items"]) == 1
        item = updates["items"][0]
        assert item["application_id"] == app_id and item["reply_state"] == "review"
        item_url = url + f"/updates/{item['id']}"
        assert (
            client.put(
                f"/workspace/{user_id+99999}/updates/{item['id']}/seen"
            ).status_code
            == 403
        )
        assert client.put(item_url + "/seen").json() == {"seen": True}
        for _ in range(2):
            assert (
                client.put(
                    item_url + "/reply", json={"text": "Tuesday works for me."}
                ).status_code
                == 202
            )
        if lost_send:
            google.send.side_effect = TimeoutError()
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(run, ["reply", "reply"]))
        run("reply")
        assert google.send.call_count == 1
        assert client.get(url + "/updates").json()["items"][0]["reply_state"] == (
            "check_sent" if lost_send else "sent"
        )
        assert client.post(url + "/sync", json={}).status_code == 202
        run("sheet")
        assert client.get(url).json()["sheet_synced_at"]
        batch = google.request.call_args.kwargs["json"]["requests"]
        rows = next(
            command["updateCells"]["rows"]
            for command in batch
            if command.get("updateCells", {}).get("range", {}).get("endColumnIndex")
            == 5
        )
        assert rows[0]["values"][-2:] == [
            {"userEnteredValue": {"stringValue": "applied"}},
            {"userEnteredValue": {"stringValue": "interview"}},
        ]


def test_send_addresses_reply_in_original_thread():
    google = GoogleWorkspace.__new__(GoogleWorkspace)
    google.email = "candidate@example.org"
    google.request = Mock()
    update = SimpleNamespace(
        recipient="hiring@example.org",
        subject="Example Labs interview",
        internet_id="<one@example.org>",
        reply_text=ACK,
        thread_id="thread",
    )
    google.send(update)
    data = google.request.call_args.kwargs["json"]
    mime = message_from_bytes(base64.urlsafe_b64decode(data["raw"]))
    assert data["threadId"] == "thread" and mime["To"] == update.recipient
    assert mime["References"] == mime["In-Reply-To"] == update.internet_id
    assert mime.get_payload().strip() == ACK


def test_worker_auto_receipt_requires_new_mail_and_consent(workspace, monkeypatch):
    uid, _, _ = workspace
    google = Mock()
    google.email = "owner@example.org"

    def run(task):
        return run_profile(uid, task, provider=lambda _: google)

    with TestClient(app) as client:
        client.headers["X-Camrity-Workspace-Key"] = issue_key(uid)
        url = f"/workspace/{uid}"
        prefs = {"mail_enabled": True, "ack_sender": "hiring@example.org"}
        assert client.put(url, json=prefs).status_code == 200
        from time import time

        delivered_at = int(time()) + 5
        monkeypatch.setattr(
            "src.workspace.worker.time", SimpleNamespace(time=lambda: delivered_at + 2)
        )
        latest = {**message(), "id": "new", "internalDate": str(delivered_at * 1000)}
        google.inbox.return_value = ["new", "old"]
        google.message.side_effect = lambda mid: (
            latest if mid == "new" else {**message(), "id": "old"}
        )
        run("mail")
        states = [
            row["reply_state"] for row in client.get(url + "/updates").json()["items"]
        ]
        assert states == ["auto_queued", "review"]
        assert run("reply")
        assert google.send.call_count == 1
        assert client.get(url + "/updates").json()["items"][0]["reply_state"] == "sent"
        assert client.put(url, json={"mail_enabled": False}).status_code == 200
        run("mail")
        assert google.inbox.call_count == 1


def test_google_adapter_walks_pages_and_excludes_bodies():
    google = GoogleWorkspace.__new__(GoogleWorkspace)
    google.request = Mock(
        side_effect=[
            {"messages": [{"id": "1"}], "nextPageToken": "page2"},
            {"messages": [{"id": "2"}]},
            {},
        ]
    )
    assert list(google.inbox(100, 200)) == ["1", "2"]
    assert google.request.call_args.kwargs["params"]["pageToken"] == "page2"
    google.message("1")
    assert (
        google.request.call_args.kwargs["params"]["fields"]
        == "id,threadId,labelIds,internalDate,snippet,payload/headers"
    )
