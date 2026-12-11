from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config.settings import get_database_url

engine = create_engine(get_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Provide one request session. Writers choose the commit boundary for their operation."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
