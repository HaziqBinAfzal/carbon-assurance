from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.core.authorization import (
    bearer,
    current_user,
)
from app.services.authentication import (
    authenticate,
    revoke_session,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


class LoginRequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=254,
    )

    password: str = Field(
        min_length=1,
        max_length=256,
    )


@router.post("/login")
def login(payload: LoginRequest, response: Response):
    result = authenticate(
        payload.email,
        payload.password,
    )

    if result is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
        )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get("/me")
def get_profile(user=Depends(current_user)):
    return user


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials
    = Depends(bearer),
    user=Depends(current_user),
):
    revoke_session(credentials.credentials)

    return {"status": "logged_out"}
