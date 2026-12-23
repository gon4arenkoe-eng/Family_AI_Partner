from app.core.config.settings import Settings


def test_database_url_is_derived():
    s = Settings(
        postgres_host="db",
        postgres_port=5432,
        postgres_db="x",
        postgres_user="u",
        postgres_password="p",
    )
    assert s.database_url == "postgresql+asyncpg://u:p@db:5432/x"
