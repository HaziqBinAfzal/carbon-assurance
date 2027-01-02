import psycopg

from app.core.config import settings


def database_is_ready() -> bool:
    """Check whether PostgreSQL accepts and executes a query."""

    try:
        with psycopg.connect(
            settings.database_url,
            connect_timeout=3,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                return cursor.fetchone() == (1,)

    except psycopg.Error:
        return False
