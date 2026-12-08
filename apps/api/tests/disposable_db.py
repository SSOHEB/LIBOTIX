"""Owned disposable PostgreSQL database manager with fail-closed identity verification.

Guarantees:
- Never reuses or mutates LIBOTIX_DATABASE_URL, LIBOTIX_TEST_DATABASE_URL, or fixed DB names.
- Never drops, truncates, or resets any database merely because its name contains 'test'.
- Every disposable DB uses the strict prefix `libotix_disposable_<timestamp>_<session>_<run>`,
  is created via a separate maintenance connection, is stamped with an in-DB ownership token,
  and is verified by live connection identity + ownership token before migrations or cleanup.
"""

from __future__ import annotations

import os
import re
import secrets
import uuid
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config as AlembicConfig
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

DISPOSABLE_DB_PATTERN = re.compile(
    r"^libotix_disposable_[0-9]{8}t[0-9]{6}z_[a-f0-9]{12}_[a-f0-9]{12}$"
)
_SESSION_ID = secrets.token_hex(6)

PROTECTED_DATABASE_NAMES = frozenset(
    {
        "",
        "postgres",
        "template0",
        "template1",
        "libotix",
        "libotix_dev",
        "libotix_test",
        "libotix_staging",
        "libotix_prod",
        "production",
        "staging",
        "development",
    }
)


class UnsafeDatabaseError(RuntimeError):
    """Raised when a database fails disposable naming, isolation, or ownership verification."""


@dataclass(frozen=True)
class OwnedDisposableDatabase:
    """Verified handle to a disposable database created by this exact manager."""

    db_name: str
    db_url: str
    ownership_token: str
    session_id: str
    created_at: datetime


def generate_disposable_db_name(*, now: datetime | None = None) -> str:
    """Generate a unique PostgreSQL-safe disposable database identifier (<= 61 chars)."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dt%H%M%Sz")
    run_id = uuid.uuid4().hex[:12]
    name = f"libotix_disposable_{stamp}_{_SESSION_ID}_{run_id}"
    if not DISPOSABLE_DB_PATTERN.fullmatch(name) or len(name) > 63:
        raise UnsafeDatabaseError("Generated database name violates disposable naming rules.")
    return name


def _protected_names_from_env(environment: Mapping[str, str]) -> set[str]:
    protected = set(PROTECTED_DATABASE_NAMES)
    for var in (
        "LIBOTIX_DATABASE_URL",
        "LIBOTIX_TEST_DATABASE_URL",
        "DATABASE_URL",
    ):
        raw = (environment.get(var) or "").strip()
        if not raw:
            continue
        try:
            parsed = make_url(raw)
        except Exception as exc:
            raise UnsafeDatabaseError(f"Invalid URL configured in {var}.") from exc
        if parsed.database:
            protected.add(parsed.database)
    return protected


def _quote_ident(identifier: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]{1,63}", identifier):
        raise UnsafeDatabaseError("Unsafe PostgreSQL identifier rejected.")
    return f'"{identifier}"'


class DisposableDatabaseManager:
    """Create, verify, and tear down uniquely named disposable PostgreSQL databases."""

    def __init__(
        self,
        *,
        maintenance_url: str | None = None,
        environment: Mapping[str, str] | None = None,
        engine_factory=create_engine,
    ) -> None:
        env = os.environ if environment is None else environment
        raw_maint = maintenance_url or env.get(
            "LIBOTIX_PG_MAINTENANCE_URL",
            "postgresql+psycopg://127.0.0.1:5432/postgres",
        )
        parsed = make_url(raw_maint)
        if not parsed.drivername.startswith("postgresql") or not parsed.database:
            raise UnsafeDatabaseError("Maintenance URL must be a PostgreSQL URL with a database.")
        if parsed.query:
            raise UnsafeDatabaseError("Maintenance URL query parameters are not permitted.")
        if DISPOSABLE_DB_PATTERN.fullmatch(parsed.database):
            raise UnsafeDatabaseError("Maintenance URL cannot target a disposable test database.")
        self._maintenance_url: URL = parsed
        self._protected_names = _protected_names_from_env(env)
        self._protected_names.add(parsed.database)
        self._engine_factory = engine_factory
        self._owned: dict[str, OwnedDisposableDatabase] = {}

    def _validate_candidate_name(self, db_name: str) -> None:
        if not DISPOSABLE_DB_PATTERN.fullmatch(db_name):
            raise UnsafeDatabaseError(
                f"Database name {db_name!r} does not match disposable convention."
            )
        if db_name in self._protected_names:
            raise UnsafeDatabaseError(
                f"Database name {db_name!r} conflicts with a protected or configured database."
            )

    def can_connect_maintenance(self) -> bool:
        engine: Engine | None = None
        try:
            created = self._engine_factory(self._maintenance_url, pool_pre_ping=True, future=True)
            engine = created
            with created.connect() as conn:
                return conn.execute(text("SELECT 1")).scalar_one() == 1
        except (SQLAlchemyError, OSError):
            return False
        finally:
            if engine is not None:
                engine.dispose()

    def create_disposable_db(self) -> OwnedDisposableDatabase:
        """Create a brand-new uniquely named database and record session ownership."""
        db_name = generate_disposable_db_name()
        self._validate_candidate_name(db_name)
        ownership_token = secrets.token_hex(16)
        created_at = datetime.now(UTC)

        maint_engine = self._engine_factory(
            self._maintenance_url,
            isolation_level="AUTOCOMMIT",
            pool_pre_ping=True,
            future=True,
        )
        try:
            with maint_engine.connect() as conn:
                actual_maint = conn.execute(text("SELECT current_database()")).scalar_one()
                if actual_maint != self._maintenance_url.database:
                    raise UnsafeDatabaseError(
                        "Maintenance connection actual database does not match configuration."
                    )
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": db_name},
                ).scalar_one_or_none()
                if exists is not None:
                    raise UnsafeDatabaseError(
                        f"Refusing to reuse pre-existing database {db_name!r}."
                    )
                conn.execute(text(f"CREATE DATABASE {_quote_ident(db_name)}"))
        finally:
            maint_engine.dispose()

        target_url_obj = self._maintenance_url.set(database=db_name)
        target_url = target_url_obj.render_as_string(hide_password=False)
        target_engine = self._engine_factory(target_url, pool_pre_ping=True, future=True)
        try:
            with target_engine.begin() as conn:
                actual_db = conn.execute(text("SELECT current_database()")).scalar_one()
                if actual_db != db_name:
                    raise UnsafeDatabaseError(
                        f"Connected database {actual_db!r} does not match expected {db_name!r}."
                    )
                conn.execute(
                    text(
                        "CREATE TABLE _libotix_disposable_db_owner ("
                        "db_name TEXT PRIMARY KEY, "
                        "ownership_token TEXT NOT NULL, "
                        "session_id TEXT NOT NULL, "
                        "created_at TIMESTAMPTZ NOT NULL)"
                    )
                )
                conn.execute(
                    text(
                        "INSERT INTO _libotix_disposable_db_owner "
                        "(db_name, ownership_token, session_id, created_at) "
                        "VALUES (:db_name, :token, :session_id, :created_at)"
                    ),
                    {
                        "db_name": db_name,
                        "token": ownership_token,
                        "session_id": _SESSION_ID,
                        "created_at": created_at,
                    },
                )
        finally:
            target_engine.dispose()

        handle = OwnedDisposableDatabase(
            db_name=db_name,
            db_url=target_url,
            ownership_token=ownership_token,
            session_id=_SESSION_ID,
            created_at=created_at,
        )
        self._owned[db_name] = handle
        return handle

    def verify_connection_ownership(
        self, conn: Connection, *, expected_handle: OwnedDisposableDatabase
    ) -> None:
        """Verify on an active DB connection that live DB name & ownership marker match."""
        actual_db = conn.execute(text("SELECT current_database()")).scalar_one()
        if actual_db != expected_handle.db_name:
            raise UnsafeDatabaseError(
                f"Actual live database {actual_db!r} != {expected_handle.db_name!r}."
            )
        row = conn.execute(
            text("SELECT db_name, ownership_token, session_id FROM _libotix_disposable_db_owner")
        ).fetchone()
        if row is None:
            raise UnsafeDatabaseError("Missing disposable database ownership record.")
        if (
            row[0] != expected_handle.db_name
            or row[1] != expected_handle.ownership_token
            or row[2] != _SESSION_ID
        ):
            raise UnsafeDatabaseError("Disposable database ownership marker mismatch.")

    def verify_owned_database(
        self, *, db_url: str, expected_handle: OwnedDisposableDatabase
    ) -> None:
        """Fail closed unless URL, live current_database(), and ownership marker all match."""
        try:
            parsed = make_url(db_url)
        except Exception as exc:
            raise UnsafeDatabaseError("Invalid disposable database URL.") from exc

        if not parsed.database or parsed.database != expected_handle.db_name:
            raise UnsafeDatabaseError("Database URL name does not match owned disposable handle.")

        self._validate_candidate_name(parsed.database)

        owned = self._owned.get(expected_handle.db_name)
        if owned is None or owned.ownership_token != expected_handle.ownership_token:
            raise UnsafeDatabaseError(
                f"Database {expected_handle.db_name!r} is not owned by the current test session."
            )

        if parsed.query or db_url != owned.db_url or expected_handle != owned:
            raise UnsafeDatabaseError("Disposable URL or handle differs from the owned binding.")

        if parsed.host != self._maintenance_url.host or parsed.port != self._maintenance_url.port:
            raise UnsafeDatabaseError("Database host/port does not match maintenance server.")

        engine = self._engine_factory(db_url, pool_pre_ping=True, future=True)
        try:
            with engine.connect() as conn:
                self.verify_connection_ownership(conn, expected_handle=expected_handle)
        except UnsafeDatabaseError:
            raise
        except (SQLAlchemyError, OSError) as exc:
            raise UnsafeDatabaseError(
                "Unable to verify disposable database identity; failing closed."
            ) from exc
        finally:
            engine.dispose()

    def alembic_config(
        self,
        owned: OwnedDisposableDatabase,
        *,
        ini_path: Path,
        script_location: Path,
    ) -> AlembicConfig:
        """Build an AlembicConfig tightly bound to a verified disposable DB handle."""
        self.verify_owned_database(db_url=owned.db_url, expected_handle=owned)
        cfg = AlembicConfig(str(ini_path))
        cfg.set_main_option("script_location", str(script_location))
        cfg.set_main_option("sqlalchemy.url", owned.db_url)
        cfg.attributes["libotix_disposable_manager"] = self
        cfg.attributes["libotix_disposable_handle"] = owned
        cfg.attributes["libotix_disposable_url"] = owned.db_url
        return cfg

    def drop_owned_database(self, handle: OwnedDisposableDatabase) -> None:
        """Verify ownership then drop ONLY the exact owned disposable database."""
        self.verify_owned_database(db_url=handle.db_url, expected_handle=handle)

        maint_engine = self._engine_factory(
            self._maintenance_url,
            isolation_level="AUTOCOMMIT",
            pool_pre_ping=True,
            future=True,
        )
        try:
            with maint_engine.connect() as conn:
                actual_maint = conn.execute(text("SELECT current_database()")).scalar_one()
                if actual_maint != self._maintenance_url.database:
                    raise UnsafeDatabaseError(
                        "Maintenance connection database mismatch during cleanup."
                    )
                conn.execute(
                    text(
                        "SELECT pg_terminate_backend(pid) "
                        "FROM pg_stat_activity "
                        "WHERE datname = :db_name AND pid <> pg_backend_pid()"
                    ),
                    {"db_name": handle.db_name},
                )
                conn.execute(text(f"DROP DATABASE IF EXISTS {_quote_ident(handle.db_name)}"))
        finally:
            maint_engine.dispose()
        self._owned.pop(handle.db_name, None)

    @contextmanager
    def disposable_database(self) -> Generator[OwnedDisposableDatabase, None, None]:
        """Yield a verified disposable DB and clean up only that exact DB on exit."""
        handle = self.create_disposable_db()
        try:
            self.verify_owned_database(db_url=handle.db_url, expected_handle=handle)
            yield handle
        finally:
            self.drop_owned_database(handle)
