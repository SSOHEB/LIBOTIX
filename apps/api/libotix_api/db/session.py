"""SQLAlchemy engine and session lifecycle management for PostgreSQL 16."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker


class DatabaseManager:
    """Manage pooled synchronous PostgreSQL connections and fail-closed health checks."""

    def __init__(self, database_url: str) -> None:
        self._engine: Engine = create_engine(
            database_url,
            pool_pre_ping=True,
            future=True,
        )
        self._session_factory = sessionmaker(
            bind=self._engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @property
    def engine(self) -> Engine:
        return self._engine

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        db = self._session_factory()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def health_check(self) -> bool:
        """Return exact boolean True only when PostgreSQL responds to SELECT 1."""
        try:
            with self._engine.connect() as conn:
                result = conn.execute(text("SELECT 1")).scalar_one()
                return result == 1
        except (SQLAlchemyError, OSError):
            return False

    def dispose(self) -> None:
        self._engine.dispose()
