"""Check the deployed grant script against a disposable PostgreSQL database."""

import os
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from database import get_database_url


def test_app_grants_are_narrow_and_repeatable():
    # Never create roles or databases against a cloud or shared database.
    if (
        os.getenv("GRANT_TEST_DISPOSABLE_POSTGRES") != "true"
        or (os.getenv("DB_HOST") or "").partition(":")[0]
        not in ("localhost", "127.0.0.1")
        or os.getenv("DB_NAME") != "wishlist_test"
        or os.getenv("DB_SSLMODE") != "disable"
    ):
        pytest.skip("Grant integration test requires disposable local PostgreSQL")

    admin_engine = create_engine(get_database_url())
    database_name = f"grant_test_{uuid4().hex}"
    created_role = False
    created_database = False
    try:
        with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
            if db.execute(text("SELECT 1 FROM pg_roles WHERE rolname='wishlist_app'")).scalar():
                pytest.skip("wishlist_app already exists in this PostgreSQL cluster")
            db.exec_driver_sql("CREATE ROLE wishlist_app LOGIN PASSWORD 'ci-only-password'")
            created_role = True
            db.exec_driver_sql(f"CREATE DATABASE {database_name}")
            created_database = True

        test_engine = create_engine(get_database_url().set(database=database_name))
        env = os.environ.copy()
        env["DB_NAME"] = database_name
        for key in tuple(env):
            if key.startswith("DB_MIGRATION_"):
                env.pop(key)
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=env, check=True, capture_output=True, text=True,
        )

        with test_engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE public.private_notes (id integer)")
            db.exec_driver_sql("CREATE SEQUENCE public.private_notes_seq")
            db.exec_driver_sql("GRANT CREATE ON SCHEMA public TO wishlist_app")
            db.exec_driver_sql("GRANT ALL ON ALL TABLES IN SCHEMA public TO wishlist_app")
            db.exec_driver_sql("GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO wishlist_app")
            db.exec_driver_sql(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                "GRANT ALL ON TABLES TO wishlist_app"
            )
            db.exec_driver_sql(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                "GRANT ALL ON SEQUENCES TO wishlist_app"
            )

        for _ in range(2):
            subprocess.run(
                [sys.executable, "grant_app_role.py"],
                env=env, check=True, capture_output=True, text=True,
            )

        with test_engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE public.future_private (id integer)")
            db.exec_driver_sql("CREATE SEQUENCE public.future_private_seq")
            for table in ("users", "wishlists", "wish_items", "wish_item_statuses"):
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                    assert db.execute(
                        text("SELECT has_table_privilege('wishlist_app', :table, :privilege)"),
                        {"table": f"public.{table}", "privilege": privilege},
                    ).scalar_one()
                assert db.execute(
                    text("SELECT has_sequence_privilege('wishlist_app', :sequence, 'USAGE')"),
                    {"sequence": f"public.{table}_id_seq"},
                ).scalar_one()
                assert not db.execute(
                    text("SELECT has_sequence_privilege('wishlist_app', :sequence, 'SELECT')"),
                    {"sequence": f"public.{table}_id_seq"},
                ).scalar_one()
                assert not db.execute(
                    text("SELECT has_table_privilege('wishlist_app', :table, 'TRUNCATE')"),
                    {"table": f"public.{table}"},
                ).scalar_one()
            for table in ("alembic_version", "private_notes", "future_private"):
                assert not db.execute(
                    text("SELECT has_table_privilege('wishlist_app', :table, 'SELECT')"),
                    {"table": f"public.{table}"},
                ).scalar_one()
            for sequence in ("private_notes_seq", "future_private_seq"):
                assert not db.execute(
                    text("SELECT has_sequence_privilege('wishlist_app', :sequence, 'USAGE')"),
                    {"sequence": f"public.{sequence}"},
                ).scalar_one()
            assert not db.execute(
                text("SELECT has_schema_privilege('wishlist_app', 'public', 'CREATE')")
            ).scalar_one()

        app_url = get_database_url().set(
            database=database_name, username="wishlist_app", password="ci-only-password"
        )
        with create_engine(app_url).begin() as db:
            assert db.execute(text("SELECT count(*) FROM public.users")).scalar_one() == 0
            assert db.execute(
                text("INSERT INTO public.users (email) VALUES ('local@example.test') RETURNING id")
            ).scalar_one() > 0
        test_engine.dispose()
    finally:
        with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
            if created_database:
                db.exec_driver_sql(f"DROP DATABASE {database_name} WITH (FORCE)")
            if created_role:
                db.exec_driver_sql("DROP ROLE wishlist_app")
        admin_engine.dispose()
