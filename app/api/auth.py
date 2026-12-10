import secrets

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import (
    audit,
    current_user,
    hash_password,
    token_fingerprint,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

SESSION_SECONDS = 28800
DUMMY_HASH = hash_password(secrets.token_hex(32))


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


def check_origin(request):
    origin = request.headers.get("origin")

    if origin and origin not in {
        "http://localhost:18175",
        "http://127.0.0.1:18175",
        "http://testserver",
    }:
        raise HTTPException(403, "Origin not allowed")


@router.post("/login")
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response,
):
    check_origin(request)

    username = credentials.username.strip().lower()

    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT * FROM users
                WHERE username = %s
            """, (username,))

            user = cursor.fetchone()

            password_hash = (
                user["password_hash"] if user else DUMMY_HASH
            )

            valid_password = verify_password(
                credentials.password,
                password_hash
            )

            if not user or not user["active"] or not valid_password:
                audit(
                    cursor,
                    user["id"] if user else None,
                    "login",
                    None,
                    "denied"
                )

                connection.commit()

                raise HTTPException(
                    401, "Invalid username or password"
                )

            previous = request.cookies.get("carbon_session")

            if previous:
                cursor.execute("""
                    DELETE FROM sessions
                    WHERE token_hash = %s
                """, (token_fingerprint(previous),))

            cursor.execute("""
                DELETE FROM sessions
                WHERE expires_at <= NOW()
            """)

            token = secrets.token_urlsafe(48)

            cursor.execute("""
                INSERT INTO sessions
                    (token_hash, user_id, expires_at)
                VALUES (
                    %s, %s,
                    NOW() + INTERVAL '8 hours'
                )
            """, (token_fingerprint(token), user["id"]))

            audit(
                cursor,
                user["id"],
                "login",
                None,
                "success"
            )

    response.set_cookie(
        key="carbon_session",
        value=token,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )

    response.headers["Cache-Control"] = "no-store"

    return {
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
    }


@router.get("/me")
def me(
    response: Response,
    user=Depends(current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    user=Depends(current_user),
):
    check_origin(request)

    token = request.cookies.get("carbon_session")

    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                DELETE FROM sessions
                WHERE token_hash = %s
            """, (token_fingerprint(token),))

            audit(
                cursor,
                user["id"],
                "logout",
                None,
                "success"
            )

    response.delete_cookie("carbon_session", path="/")
    response.headers["Cache-Control"] = "no-store"

    return {"status": "logged_out"}
