from datetime import datetime
from sqlalchemy.orm import Session
from src.models.application import Application, ApplicationStatusLog


class StatusLogger:
    @staticmethod
    def log_status(
        db: Session, application_id: int, status: str, reason: str = None
    ) -> None:
        """
        Log a status change for an application and update the application record.
        """
        app = db.get(Application, application_id)
        if app is None:
            return

        db.add(ApplicationStatusLog(application_id=application_id, status=status, reason=reason))
        app.status = status
        app.failure_reason = reason if status in {"failed", "needs_action"} else None
        if status == "applied" and app.applied_at is None:
            app.applied_at = datetime.utcnow()

        db.commit()
