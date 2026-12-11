"""Google identity, revocable sessions and profile-owned study data."""

from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from src.models import Base


def user_key():
    return Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class GoogleAccount(Base):
    __tablename__ = "google_accounts"
    user_id = user_key()
    subject = Column(String, nullable=False, unique=True)
    files = Column(Text)
    mail = Column(Text)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest = Column(String, primary_key=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at = Column(BigInteger, nullable=False)


class CodingProfile(Base):
    __tablename__ = "coding_profiles"
    user_id = user_key()
    platform = Column(String, primary_key=True)
    handle = Column(String, nullable=False)
    solved = Column(JSON, nullable=False)
    cursor = Column(BigInteger, nullable=False)
    has_more = Column(Integer, nullable=False)
    synced_at = Column(BigInteger, nullable=False)


class StudyNote(Base):
    __tablename__ = "study_notes"
    user_id = user_key()
    topic = Column(String, primary_key=True)
    content = Column(Text, nullable=False)


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"
    id = Column(Integer, primary_key=True, autoincrement=False)
    slug = Column(String, nullable=False, unique=True)
    title = Column(String, nullable=False)
    difficulty = Column(String, nullable=False)


class CompanyQuestion(Base):
    __tablename__ = "company_questions"
    company = Column(String, primary_key=True)
    period = Column(String, primary_key=True)
    question_id = Column(
        Integer, ForeignKey("interview_questions.id"), primary_key=True
    )
    acceptance = Column(Numeric(5, 2), nullable=False)
    frequency = Column(Numeric(5, 2), nullable=False)
