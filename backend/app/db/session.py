"""Database engine and session management for QueryMind app database."""

import os
from pathlib import Path
from typing import Generator
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Load .env from workspace root or current directory
root_env = Path(__file__).resolve().parents[3] / ".env"
if root_env.exists():
    load_dotenv(root_env)
load_dotenv()


def get_database_url() -> str:
    """Return normalized SQLAlchemy PostgreSQL connection URL for app DB."""
    url = os.getenv("DATABASE_URL_APP", "")
    if not url:
        url = "postgresql+psycopg://postgres:steve%40123joy@localhost:5433/querymind_app"
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


engine = create_engine(get_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
