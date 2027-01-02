"""Authenticated architecture inspection."""

from fastapi import APIRouter, Depends

from app.core.authorization import require_roles
from app.services.architecture.topology import architecture

router = APIRouter(
    prefix="/api/architecture",
    tags=["Architecture"],
    dependencies=[
        Depends(require_roles("administrator"))
    ],
)


@router.get("")
def inspect_architecture():
    return architecture()
