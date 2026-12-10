from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.api.auth import check_origin
from app.core.database import connect
from app.core.security import current_user, audit
from app.core.authorization import (
    require_roles,
    require_period,
)

router = APIRouter(prefix="/api", tags=["Finding review"])


class ReviewNote(BaseModel):
    note: str = Field(min_length=10, max_length=2000)


def get_finding(cursor, finding_id):
    cursor.execute("""
        SELECT id, period_id, status
        FROM findings
        WHERE id = %s
    """, (finding_id,))

    finding = cursor.fetchone()

    if finding is None:
        raise HTTPException(404, "Finding not found")

    return finding


@router.get("/findings/{finding_id}/notes")
def list_notes(
    finding_id: str,
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):
    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            finding = get_finding(cursor, finding_id)
            require_period(finding["period_id"], user)

            cursor.execute("""
                SELECT id, actor_id, actor_role,
                       note, created_at
                FROM review_notes
                WHERE finding_id = %s
                ORDER BY id
            """, (finding_id,))

            return cursor.fetchall()


@router.post("/findings/{finding_id}/notes", status_code=201)
def add_note(
    finding_id: str,
    payload: ReviewNote,
    request: Request,
    user=Depends(require_roles("sustainability")),
):
    check_origin(request)

    note = payload.note.strip()

    if len(note) < 10:
        raise HTTPException(422, "Note is too short")

    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            finding = get_finding(cursor, finding_id)
            require_period(finding["period_id"], user)

            if finding["status"] != "open":
                raise HTTPException(
                    409, "Finding is not open for investigation"
                )

            cursor.execute("""
                INSERT INTO review_notes
                    (finding_id, actor_id, actor_role, note)
                VALUES (%s, %s, %s, %s)
                RETURNING id, actor_id, actor_role,
                          note, created_at
            """, (
                finding_id,
                user["id"],
                user["role"],
                note,
            ))

            result = cursor.fetchone()

            audit(
                cursor,
                user["id"],
                "review_note_added",
                finding_id,
                "success",
            )

            return result
