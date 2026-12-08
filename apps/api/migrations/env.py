"""Alembic migration environment for LIBOTIX CT-04 PostgreSQL 16 schema."""

from __future__ import annotations

import os
import re
import sys
from logging.config import fileConfig
from pathlib import Path

import sqlalchemy as sa
from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import make_url

_API_ROOT = Path(__file__).resolve().parents[1]
if str(_API_ROOT) not in sys.path:
    sys.path.insert(0, str(_API_ROOT))

import libotix_api.db.models  # noqa: F401
from libotix_api.db.base import Base

_DISPOSABLE_DB_RE = re.compile(r"^libotix_disposable_[0-9]{8}t[0-9]{6}z_[a-f0-9]{12}_[a-f0-9]{12}$")
_DISPOSABLE_ATTR_KEYS = (
    "libotix_disposable_manager",
    "libotix_disposable_handle",
    "libotix_disposable_url",
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _extract_db_name(raw_url: str | None) -> str | None:
    if not raw_url or not raw_url.strip():
        return None
    try:
        parsed = make_url(raw_url.strip())
    except Exception as exc:
        raise RuntimeError("Invalid PostgreSQL URL supplied to Alembic.") from exc
    return parsed.database


def _is_disposable_db_name(db_name: str | None) -> bool:
    return bool(db_name and _DISPOSABLE_DB_RE.fullmatch(db_name))


def _resolve_verified_disposable_binding() -> tuple[object, object] | None:
    """Validate explicit disposable DB ownership or preserve normal non-test CLI URL resolution."""
    attrs = config.attributes
    has_any_attr = any(k in attrs for k in _DISPOSABLE_ATTR_KEYS)
    configured_url = config.get_main_option("sqlalchemy.url")
    configured_db = _extract_db_name(configured_url)
    is_disposable_target = has_any_attr or _is_disposable_db_name(configured_db)

    if is_disposable_target:
        manager = attrs.get("libotix_disposable_manager")
        handle = attrs.get("libotix_disposable_handle")
        expected_url = attrs.get("libotix_disposable_url")
        if (
            manager is None
            or handle is None
            or not isinstance(expected_url, str)
            or not expected_url
            or not hasattr(manager, "verify_owned_database")
            or not hasattr(manager, "verify_connection_ownership")
        ):
            raise RuntimeError(
                "Disposable database migrations require verified DisposableDatabaseManager ownership."
            )

        handle_url = getattr(handle, "db_url", None)
        handle_name = getattr(handle, "db_name", None)
        if configured_url != expected_url or handle_url != expected_url:
            raise RuntimeError("Alembic URL does not match verified disposable database handle.")
        if not _is_disposable_db_name(handle_name) or configured_db != handle_name:
            raise RuntimeError("Disposable database name failed strict naming validation.")

        # Never allow LIBOTIX_DATABASE_URL / LIBOTIX_TEST_DATABASE_URL to match or redirect disposable DBs.
        for env_var in ("LIBOTIX_DATABASE_URL", "LIBOTIX_TEST_DATABASE_URL"):
            env_val = (os.environ.get(env_var) or "").strip()
            if env_val and _extract_db_name(env_val) == handle_name:
                raise RuntimeError(f"{env_var} cannot target the verified disposable database.")

        manager.verify_owned_database(db_url=expected_url, expected_handle=handle)  # type: ignore[attr-defined]
        return manager, handle

    # Normal non-test application / CLI path: preserve LIBOTIX_DATABASE_URL behavior safely.
    env_db_url = (os.environ.get("LIBOTIX_DATABASE_URL") or "").strip()
    if env_db_url:
        if _is_disposable_db_name(_extract_db_name(env_db_url)):
            raise RuntimeError(
                "Disposable database migrations via LIBOTIX_DATABASE_URL without verified ownership are prohibited."
            )
        config.set_main_option("sqlalchemy.url", env_db_url)
    return None


def run_migrations_offline() -> None:
    binding = _resolve_verified_disposable_binding()
    if binding is not None:
        raise RuntimeError("Offline migrations are prohibited for verified disposable databases.")
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    binding = _resolve_verified_disposable_binding()
    connectable = sa.engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        if binding is not None:
            manager, handle = binding
            manager.verify_connection_ownership(connection, expected_handle=handle)  # type: ignore[attr-defined]
            if connection.in_transaction():
                connection.rollback()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
