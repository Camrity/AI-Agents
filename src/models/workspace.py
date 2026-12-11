"""Settings for one profile's assistant and its durable inbox notifications."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)

from src.models import Base


class WorkspaceAgent(Base):
    __tablename__ = "workspace_agents"

    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    name = Column(String, nullable=False, default="Scout")
    mail_enabled = Column(Boolean, nullable=False, default=False)
    ack_sender = Column(String, nullable=False, default="")
    ack_since = Column(BigInteger, nullable=True)
    spreadsheet_id = Column(String, nullable=False, default="")
    auto_sync = Column(Boolean, nullable=False, default=False)
    sync_requested = Column(Boolean, nullable=False, default=False)
    mail_cursor = Column(BigInteger, nullable=True)
    sheet_synced_at = Column(BigInteger, nullable=True)
    sheet_error = Column(String, nullable=True)
    mail_error = Column(String, nullable=True)


class MailUpdate(Base):
    __tablename__ = "mail_updates"
    __table_args__ = (UniqueConstraint("user_id", "message_id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("workspace_agents.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    application_id = Column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    message_id = Column(String, nullable=False)
    thread_id = Column(String, nullable=False)
    internet_id = Column(String, nullable=False)
    recipient = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    received_at = Column(BigInteger, nullable=False)
    seen = Column(Boolean, nullable=False, default=False)
    reply_state = Column(String, nullable=False, default="none")
    reply_text = Column(String, nullable=False, default="")
