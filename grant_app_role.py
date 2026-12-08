"""Give the API data access after migrations, without schema ownership."""

from sqlalchemy import create_engine

from database import get_database_url


with create_engine(get_database_url(migration=True)).begin() as db:
    db.exec_driver_sql(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM wishlist_app"
    )
    db.exec_driver_sql(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE USAGE, SELECT ON SEQUENCES FROM wishlist_app"
    )
    db.exec_driver_sql("GRANT USAGE ON SCHEMA public TO wishlist_app")
    for table in ("users", "wishlists", "wish_items", "wish_item_statuses"):
        db.exec_driver_sql(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.{table} TO wishlist_app"
        )
    db.exec_driver_sql("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO wishlist_app")
    db.exec_driver_sql("REVOKE ALL ON TABLE public.alembic_version FROM wishlist_app")
