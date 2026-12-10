import json
import sys

from app.core.database import connect
from app.core.security import hash_password


def seed(accounts):
    with connect() as connection:
        with connection.cursor() as cursor:
            for account in accounts:
                cursor.execute("""
                    INSERT INTO users
                        (id, username, display_name,
                         password_hash, role)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    account["id"],
                    account["username"],
                    account["display_name"],
                    hash_password(account["password"]),
                    account["role"],
                ))

            cursor.execute("""
                INSERT INTO period_access
                    (user_id, period_id)
                VALUES ('USER-AUDITOR', '2026-11')
                ON CONFLICT DO NOTHING
            """)

    print("Three demo identities initialized")


if __name__ == "__main__":
    seed(json.load(sys.stdin))
