from psycopg.rows import dict_row

from app.core.database import connect

from app.services.compliance.register import SOURCES


def classify(previous_hash, current_hash):

    if not current_hash:
        return "CHECK_FAILED"

    if not previous_hash:
        return "BASELINE_CAPTURED"

    if previous_hash != current_hash:
        return "SOURCE_CHANGED"

    return "UNCHANGED"


def record_observation(source_id, digest, detail=""):

    if source_id not in SOURCES:
        raise ValueError("Unknown regulatory source")

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT content_sha256
                FROM regulatory_observations
                WHERE source_id = %s
                  AND content_sha256 IS NOT NULL
                ORDER BY id DESC
                LIMIT 1
            """, (source_id,))

            previous = cur.fetchone()

            status = classify(
                previous["content_sha256"]
                if previous else None,
                digest,
            )

            cur.execute("""
                INSERT INTO regulatory_observations (
                    source_id, content_sha256,
                    status, detail
                )
                VALUES (%s, %s, %s, %s)
                RETURNING *
            """, (
                source_id,
                digest,
                status,
                detail[:500],
            ))

            return cur.fetchone()


def source_status():

    result = []

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            for source_id, source in SOURCES.items():

                cur.execute("""
                    SELECT *
                    FROM regulatory_observations
                    WHERE source_id = %s
                    ORDER BY id DESC
                    LIMIT 1
                """, (source_id,))

                latest = cur.fetchone()

                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM regulatory_observations
                        WHERE source_id = %s
                          AND status = 'SOURCE_CHANGED'
                    ) AS changed
                """, (source_id,))

                changed = cur.fetchone()["changed"]

                result.append({
                    "source_id": source_id,
                    **source,
                    "latest_check": latest,
                    "source_change_requires_review": changed,
                    "legal_review_required": True,
                })

    return result
