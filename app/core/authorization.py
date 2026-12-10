from fastapi import Depends, HTTPException

from app.core.database import connect
from app.core.security import current_user, audit


def deny(user, resource):
    with connect() as connection:
        with connection.cursor() as cursor:
            audit(
                cursor,
                user["id"],
                "access_denied",
                resource,
                "denied",
            )

    raise HTTPException(403, "Access denied")


def require_roles(*roles):
    def check(user=Depends(current_user)):
        if user["role"] not in roles:
            deny(user, "role:" + ",".join(roles))
        return user

    return check


def allowed_periods(user):
    if user["role"] in ("sustainability", "verifier"):
        return None

    if user["role"] != "auditor":
        deny(user, "reporting_periods")

    with connect() as connection:
        rows = connection.execute("""
            SELECT period_id
            FROM period_access
            WHERE user_id = %s
        """, (user["id"],)).fetchall()

    return {row[0] for row in rows}


def require_period(period_id, user):
    allowed = allowed_periods(user)

    if allowed is not None and period_id not in allowed:
        deny(user, f"period:{period_id}")

    return user
