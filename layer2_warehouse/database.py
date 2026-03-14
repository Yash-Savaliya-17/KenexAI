from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config.settings import get_settings

_settings = get_settings()
engine = create_engine(_settings.DB_URL, echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_session():
    """Get a new database session. Caller must close it."""
    return SessionLocal()
