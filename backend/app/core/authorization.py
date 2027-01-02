from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

import psycopg
from app.core.config import settings
from app.services.authentication import (
    resolve_session,
    record_security_event,
)


bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer),
):
    """Require an active authenticated session."""

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = resolve_session(credentials.credentials)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_roles(*allowed_roles: str):
    """Create a role-based authorization dependency."""

    def authorize(user=Depends(current_user)):
        if user["role"] not in allowed_roles:
            with psycopg.connect(
                settings.database_url,
                connect_timeout=3,
            ) as connection:
                with connection.cursor() as cursor:
                    record_security_event(
                        cursor,
                        user["id"],
                        "authorization.access",
                        "denied",
                        {
                            "required_roles": list(allowed_roles),
                            "actual_role": user["role"],
                        },
                    )

            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions",
            )

        return user

    return authorize
