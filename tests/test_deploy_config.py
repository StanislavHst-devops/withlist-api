from database import get_database_url


def test_app_and_migration_use_separate_neon_hosts_and_roles(monkeypatch):
    monkeypatch.setenv("DB_HOST", "staging-pooler.neon.tech")
    monkeypatch.setenv("DB_USER", "wishlist_app")
    monkeypatch.setenv("DB_PASSWORD", "app-test-password")
    monkeypatch.setenv("DB_MIGRATION_HOST", "staging.neon.tech")
    monkeypatch.setenv("DB_MIGRATION_USER", "neondb_owner")
    monkeypatch.setenv("DB_MIGRATION_PASSWORD", "owner-test-password")
    monkeypatch.setenv("DB_NAME", "neondb")
    monkeypatch.setenv("DB_SSLMODE", "require")

    app_url = get_database_url()
    migration_url = get_database_url(migration=True)

    assert (app_url.host, app_url.username) == ("staging-pooler.neon.tech", "wishlist_app")
    assert (migration_url.host, migration_url.username) == ("staging.neon.tech", "neondb_owner")
    assert app_url.password == "app-test-password"
    assert migration_url.password == "owner-test-password"
    assert app_url.query["sslmode"] == migration_url.query["sslmode"] == "require"


def test_migration_falls_back_to_local_database_settings(monkeypatch):
    monkeypatch.setenv("DB_HOST", "127.0.0.1:5433")
    monkeypatch.setenv("DB_USER", "local")
    monkeypatch.setenv("DB_PASSWORD", "local-test-password")
    monkeypatch.setenv("DB_NAME", "wishlist_test")
    monkeypatch.delenv("DB_PORT", raising=False)
    for name in ("HOST", "USER", "PASSWORD", "PORT"):
        monkeypatch.delenv(f"DB_MIGRATION_{name}", raising=False)

    url = get_database_url(migration=True)

    assert (url.host, url.port, url.username, url.database) == (
        "127.0.0.1", 5433, "local", "wishlist_test"
    )


def test_version_reads_image_sha(monkeypatch):
    from fastapi.testclient import TestClient

    from main import app

    monkeypatch.setenv("APP_SHA", "0123456789abcdef")
    assert TestClient(app).get("/version").json() == {"sha": "0123456789abcdef"}


def test_api_keeps_serving_when_redis_is_unavailable(monkeypatch):
    import redis
    from fastapi.testclient import TestClient

    import main

    class UnavailableRedis:
        def get(self, *_):
            raise redis.ConnectionError("test Redis outage")

        def setex(self, *_):
            raise redis.ConnectionError("test Redis outage")

        def ping(self):
            raise redis.ConnectionError("test Redis outage")

    monkeypatch.setattr(main, "redis_client", UnavailableRedis())
    monkeypatch.setattr(main, "get_wishlists", lambda _: [])
    client = TestClient(main.app)

    assert client.get("/health").json()["redis"] == "unhealthy"
    assert client.get("/wishlists").json() == []
