from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def get_engine():
    """Construct lazily: health and app startup work without PostgreSQL."""
    return create_engine(get_settings().database_url, pool_pre_ping=True)
