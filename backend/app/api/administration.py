import psycopg

from fastapi import APIRouter, Depends
from psycopg.rows import dict_row

from app.core.config import settings
from app.core.authorization import require_roles


router = APIRouter(
    prefix="/api/administration",
    tags=["Administration"],
)


@router.get("/identity-summary")
def identity_summary(
    user=Depends(require_roles("administrator")),
):
    """Return live identity-system statistics."""

    with psycopg.connect(
        settings.database_url,
        row_factory=dict_row,
        connect_timeout=3,
    ) as connection:

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT role,
                       COUNT(*) AS total,
                       COUNT(*) FILTER (
                           WHERE is_active
                       ) AS active
                FROM assurance.users
                GROUP BY role
                ORDER BY role
            """)

            users = cursor.fetchall()

            cursor.execute("""
                SELECT COUNT(*) AS active_sessions
                FROM assurance.sessions
                WHERE revoked_at IS NULL
                  AND expires_at > NOW()
            """)

            sessions = cursor.fetchone()

    return {
        "users_by_role": users,
        "active_sessions": sessions["active_sessions"],
    }
