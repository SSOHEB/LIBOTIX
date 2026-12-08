"""Regression tests proving destructive DB guards reject unowned, shared, and mismatched DBs."""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from disposable_db import (
    DisposableDatabaseManager,
    OwnedDisposableDatabase,
    UnsafeDatabaseError,
    generate_disposable_db_name,
)


class _RecordingConnection:
    def __init__(
        self,
        *,
        actual_db: str,
        owner_row: tuple[str, str, str] | None,
        executed_sql: list[str],
        raise_on_owner_query: bool = False,
    ) -> None:
        self._actual_db = actual_db
        self._owner_row = owner_row
        self._executed_sql = executed_sql
        self._raise_on_owner_query = raise_on_owner_query

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def execute(self, stmt, _params=None):  # type: ignore[no-untyped-def]
        sql = str(stmt)
        self._executed_sql.append(sql)

        class _Result:
            def __init__(self, scalar_val=None, row_val=None) -> None:
                self._scalar = scalar_val
                self._row = row_val

            def scalar_one(self):
                return self._scalar

            def fetchone(self):
                return self._row

        if "SELECT current_database()" in sql:
            return _Result(scalar_val=self._actual_db)
        if "FROM _libotix_disposable_db_owner" in sql:
            if self._raise_on_owner_query:
                raise OSError("connection lost")
            return _Result(row_val=self._owner_row)
        return _Result()


class _RecordingEngine:
    def __init__(
        self,
        *,
        actual_db: str,
        owner_row: tuple[str, str, str] | None,
        executed_sql: list[str],
        raise_on_owner_query: bool = False,
    ) -> None:
        self._conn = _RecordingConnection(
            actual_db=actual_db,
            owner_row=owner_row,
            executed_sql=executed_sql,
            raise_on_owner_query=raise_on_owner_query,
        )

    def connect(self) -> _RecordingConnection:
        return self._conn

    def dispose(self) -> None:
        return None


def _fake_handle(db_name: str, *, session_id: str = "s1") -> OwnedDisposableDatabase:
    return OwnedDisposableDatabase(
        db_name=db_name,
        db_url=f"postgresql+psycopg://127.0.0.1:5432/{db_name}",
        ownership_token="tok-" + "a" * 28,
        session_id=session_id,
        created_at=datetime.now(UTC),
    )


@pytest.mark.parametrize(
    "forbidden_name",
    [
        "libotix_production",
        "libotix_prod",
        "libotix_dev",
        "libotix_shared_staging",
        "customer_orders",
        "libotix_test",
        "my_other_test_db",
        "postgres",
    ],
)
def test_rejects_production_dev_arbitrary_and_generic_test_names_without_sql(
    forbidden_name: str,
) -> None:
    executed_sql: list[str] = []
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={"LIBOTIX_DATABASE_URL": "postgresql+psycopg://127.0.0.1:5432/libotix_dev"},
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db=forbidden_name,
            owner_row=(forbidden_name, "tok-" + "a" * 28, "s1"),
            executed_sql=executed_sql,
        ),
    )
    handle = _fake_handle(forbidden_name)
    with pytest.raises(UnsafeDatabaseError):
        mgr.drop_owned_database(handle)
    assert not any("DROP" in s.upper() or "TRUNCATE" in s.upper() for s in executed_sql)


def test_rejects_disposable_looking_db_not_owned_by_current_session() -> None:
    executed_sql: list[str] = []
    other_disposable = generate_disposable_db_name()
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={},
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db=other_disposable,
            owner_row=(other_disposable, "tok-wrong", "other-session"),
            executed_sql=executed_sql,
        ),
    )
    unowned_handle = _fake_handle(other_disposable)
    with pytest.raises(UnsafeDatabaseError):
        mgr.drop_owned_database(unowned_handle)
    assert not any("DROP" in s.upper() for s in executed_sql)


def test_rejects_configured_app_or_test_env_database_and_identity_mismatch() -> None:
    executed_sql: list[str] = []
    valid_name = generate_disposable_db_name()
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={
            "LIBOTIX_TEST_DATABASE_URL": f"postgresql+psycopg://127.0.0.1:5432/{valid_name}"
        },
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db="wrong_live_database",
            owner_row=(valid_name, "tok-" + "a" * 28, "s1"),
            executed_sql=executed_sql,
        ),
    )
    handle = _fake_handle(valid_name)
    mgr._owned[valid_name] = handle

    with pytest.raises(UnsafeDatabaseError):
        mgr.verify_owned_database(db_url=handle.db_url, expected_handle=handle)
    with pytest.raises(UnsafeDatabaseError):
        mgr.drop_owned_database(handle)
    assert not any("DROP" in s.upper() for s in executed_sql)


def test_fails_closed_when_actual_connection_database_differs_from_expected() -> None:
    executed_sql: list[str] = []
    valid_name = generate_disposable_db_name()
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={},
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db="libotix_dev",
            owner_row=(valid_name, "tok-" + "a" * 28, "s1"),
            executed_sql=executed_sql,
        ),
    )
    handle = _fake_handle(valid_name)
    mgr._owned[valid_name] = handle

    with pytest.raises(UnsafeDatabaseError):
        mgr.drop_owned_database(handle)
    assert not any("DROP" in s.upper() for s in executed_sql)


def test_fails_closed_when_identity_probe_unavailable() -> None:
    executed_sql: list[str] = []
    valid_name = generate_disposable_db_name()
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={},
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db=valid_name,
            owner_row=None,
            executed_sql=executed_sql,
            raise_on_owner_query=True,
        ),
    )
    handle = _fake_handle(valid_name)
    mgr._owned[valid_name] = handle

    with pytest.raises(UnsafeDatabaseError):
        mgr.drop_owned_database(handle)
    assert not any("DROP" in s.upper() for s in executed_sql)


def test_rejects_connection_query_redirection_before_opening_connection() -> None:
    def forbidden_engine(*args, **kwargs):
        raise AssertionError("engine must not be created")

    with pytest.raises(UnsafeDatabaseError):
        DisposableDatabaseManager(
            maintenance_url="postgresql+psycopg://127.0.0.1/postgres?host=elsewhere",
            environment={}, engine_factory=forbidden_engine,
        )
    name = generate_disposable_db_name()
    handle = _fake_handle(name)
    manager = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={}, engine_factory=forbidden_engine,
    )
    manager._owned[name] = handle
    with pytest.raises(UnsafeDatabaseError):
        manager.verify_owned_database(
            db_url=handle.db_url + "?host=elsewhere", expected_handle=handle,
        )


def test_real_postgres_disposable_db_lifecycle_and_failure_cleanup() -> None:
    mgr = DisposableDatabaseManager(environment=os.environ)
    if not mgr.can_connect_maintenance():
        pytest.skip("PostgreSQL 16 maintenance database unreachable")

    created_name: str | None = None
    # Seed a separate non-owned sentinel database check via pg_database read
    maint = mgr._engine_factory(mgr._maintenance_url, pool_pre_ping=True, future=True)
    try:
        with maint.connect() as conn:
            before_dbs = {
                row[0] for row in conn.execute(text("SELECT datname FROM pg_database")).fetchall()
            }

        with (
            pytest.raises(RuntimeError, match="simulated failure"),
            mgr.disposable_database() as owned,
        ):
            created_name = owned.db_name
            assert created_name not in before_dbs
            raise RuntimeError("simulated failure")

        assert created_name is not None
        with maint.connect() as conn:
            after_dbs = {
                row[0] for row in conn.execute(text("SELECT datname FROM pg_database")).fetchall()
            }
        assert created_name not in after_dbs
        assert before_dbs.issubset(after_dbs)
    finally:
        maint.dispose()


def test_alembic_disposable_upgrade_and_downgrade_ignore_env_db_overrides() -> None:
    """Prove LIBOTIX_DATABASE_URL and LIBOTIX_TEST_DATABASE_URL cannot redirect disposable migrations."""
    sentinel_dev_url = "postgresql+psycopg://127.0.0.1:5432/libotix_nonexistent_dev_sentinel"
    env = {
        **os.environ,
        "LIBOTIX_DATABASE_URL": sentinel_dev_url,
        "LIBOTIX_TEST_DATABASE_URL": sentinel_dev_url,
    }
    disp = DisposableDatabaseManager(environment=env)
    if not disp.can_connect_maintenance():
        pytest.skip("PostgreSQL 16 maintenance database unreachable")

    api_dir = Path(__file__).resolve().parents[1]
    with (
        patch.dict(
            os.environ,
            {
                "LIBOTIX_DATABASE_URL": sentinel_dev_url,
                "LIBOTIX_TEST_DATABASE_URL": sentinel_dev_url,
            },
        ),
        disp.disposable_database() as owned,
    ):
        cfg = disp.alembic_config(
            owned,
            ini_path=api_dir / "alembic.ini",
            script_location=api_dir / "migrations",
        )
        command.upgrade(cfg, "head")
        engine = create_engine(owned.db_url, pool_pre_ping=True, future=True)
        try:
            tables = set(inspect(engine).get_table_names())
            assert {"workspaces", "cases", "operations", "alembic_version"}.issubset(tables)
        finally:
            engine.dispose()

        command.downgrade(cfg, "base")
        engine2 = create_engine(owned.db_url, pool_pre_ping=True, future=True)
        try:
            tables_after = set(inspect(engine2).get_table_names())
            assert "cases" not in tables_after
            assert "_libotix_disposable_db_owner" in tables_after
        finally:
            engine2.dispose()


def test_alembic_fails_closed_on_mismatched_live_database_identity() -> None:
    """Prove Alembic rejects migration before SQL execution if current_database() mismatches."""
    api_dir = Path(__file__).resolve().parents[1]
    valid_name = generate_disposable_db_name()
    executed_sql: list[str] = []
    mgr = DisposableDatabaseManager(
        maintenance_url="postgresql+psycopg://127.0.0.1:5432/postgres",
        environment={},
        engine_factory=lambda url, **kw: _RecordingEngine(
            actual_db="libotix_dev",
            owner_row=(valid_name, "tok-" + "a" * 28, "s1"),
            executed_sql=executed_sql,
        ),
    )
    handle = _fake_handle(valid_name)
    mgr._owned[valid_name] = handle

    cfg = AlembicConfig(str(api_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", handle.db_url)
    cfg.attributes["libotix_disposable_manager"] = mgr
    cfg.attributes["libotix_disposable_handle"] = handle
    cfg.attributes["libotix_disposable_url"] = handle.db_url

    with pytest.raises(RuntimeError):
        command.upgrade(cfg, "head")
    assert not any("CREATE TABLE" in s.upper() or "DROP TABLE" in s.upper() for s in executed_sql)


def test_alembic_fails_closed_on_missing_or_partial_disposable_ownership() -> None:
    """Prove disposable-looking URLs or partial attributes without valid ownership fail closed."""
    api_dir = Path(__file__).resolve().parents[1]
    valid_name = generate_disposable_db_name()
    disp_url = f"postgresql+psycopg://127.0.0.1:5432/{valid_name}"

    # Case 1: disposable URL without manager/handle binding
    cfg_no_attrs = AlembicConfig(str(api_dir / "alembic.ini"))
    cfg_no_attrs.set_main_option("script_location", str(api_dir / "migrations"))
    cfg_no_attrs.set_main_option("sqlalchemy.url", disp_url)
    with pytest.raises(RuntimeError):
        command.upgrade(cfg_no_attrs, "head")

    # Case 2: partial binding (handle present, manager missing)
    cfg_partial = AlembicConfig(str(api_dir / "alembic.ini"))
    cfg_partial.set_main_option("script_location", str(api_dir / "migrations"))
    cfg_partial.set_main_option("sqlalchemy.url", disp_url)
    cfg_partial.attributes["libotix_disposable_handle"] = _fake_handle(valid_name)
    with pytest.raises(RuntimeError):
        command.downgrade(cfg_partial, "base")


def test_alembic_normal_app_cli_config_preserves_env_url_and_blocks_disposable() -> None:
    """Prove normal non-test CLI resolution uses LIBOTIX_DATABASE_URL without opening disposable paths."""
    api_dir = Path(__file__).resolve().parents[1]
    seen_urls: list[str] = []

    def _fake_engine_from_config(section, **_kw):  # type: ignore[no-untyped-def]
        seen_urls.append(str(section.get("sqlalchemy.url")))
        raise _AbortConfigure("stop before live db connect")

    class _AbortConfigure(RuntimeError):
        pass

    cfg = AlembicConfig(str(api_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_dir / "migrations"))
    with (
        patch.dict(
            os.environ, {"LIBOTIX_DATABASE_URL": "postgresql+psycopg://127.0.0.1:5432/libotix"}
        ),
        patch("sqlalchemy.engine_from_config", side_effect=_fake_engine_from_config),
        pytest.raises(_AbortConfigure),
    ):
        command.upgrade(cfg, "head")
    assert seen_urls == ["postgresql+psycopg://127.0.0.1:5432/libotix"]

    # Normal CLI env var must still refuse unowned disposable database names
    disp_name = generate_disposable_db_name()
    cfg_disp_env = AlembicConfig(str(api_dir / "alembic.ini"))
    cfg_disp_env.set_main_option("script_location", str(api_dir / "migrations"))
    with (
        patch.dict(
            os.environ,
            {"LIBOTIX_DATABASE_URL": f"postgresql+psycopg://127.0.0.1:5432/{disp_name}"},
        ),
        pytest.raises(RuntimeError),
    ):
        command.upgrade(cfg_disp_env, "head")
