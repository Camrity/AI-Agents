"""Exercise row locking with independent HTTP requests against the test database."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient

from src.api.main import app
from src.config.database import SessionLocal, get_db
from src.models import Application, Job, PrepGuide, User
from src.models.prep_guide import PracticeQuestion


def test_concurrent_start_and_conflicting_reviews(monkeypatch):
    # Other API tests install a SQLite dependency override for their fixtures.
    monkeypatch.delitem(app.dependency_overrides, get_db, raising=False)
    with SessionLocal.begin() as db:
        user = User(name="Practice test", email=f"{uuid4()}@example.org", mode="job")
        job = Job(
            company_name="Example",
            role_title="Engineer",
            jd_text="Python",
            application_url="https://example.org",
            source="test",
            listing_type="job",
        )
        db.add_all([user, job])
        db.flush()
        application = Application(user_id=user.id, job_id=job.id)
        db.add(application)
        db.flush()
        application_id, user_id, job_id = application.id, user.id, job.id

    path = f"/prep-guide/{application_id}/practice/1"

    def race(url, bodies):
        barrier = Barrier(len(bodies))

        def send(body):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.put(url, json=body)

        with ThreadPoolExecutor(max_workers=len(bodies)) as pool:
            return list(pool.map(send, bodies))

    try:
        first, second = race(path, [None, None])
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
        reviews = race(
            path + "/answers/1", [{"rating": "confident"}, {"rating": "revisit"}]
        )
        assert sorted(r.status_code for r in reviews) == [200, 409]
        with SessionLocal() as db:
            assert (
                db.query(PrepGuide).filter_by(application_id=application_id).count()
                == 1
            )
            assert (
                db.query(PracticeQuestion)
                .filter_by(application_id=application_id)
                .count()
                == 3
            )
    finally:
        with SessionLocal.begin() as db:
            db.query(PrepGuide).filter_by(application_id=application_id).delete()
            db.query(Application).filter_by(id=application_id).delete()
            db.query(Job).filter_by(id=job_id).delete()
            db.query(User).filter_by(id=user_id).delete()
