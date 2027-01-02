from getpass import getpass

import psycopg

from app.core.config import settings
from app.core.security import hash_password
from app.services.authentication import record_security_event


def main():
    print("Carbon Assurance - Administrator Setup")

    email = input("Email: ").strip().lower()
    full_name = input("Full name: ").strip()

    if (
        "@" not in email
        or len(email) > 254
        or not full_name
        or len(full_name) > 200
    ):
        raise SystemExit("Invalid account information")

    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        raise SystemExit("Passwords do not match")

    if not 12 <= len(password) <= 256:
        raise SystemExit(
            "Password must contain 12-256 characters"
        )

    with psycopg.connect(
        settings.database_url,
        connect_timeout=3,
    ) as connection:

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO assurance.users
                    (email, full_name, password_hash, role)
                VALUES (%s, %s, %s, 'administrator')
                ON CONFLICT (email) DO NOTHING
                RETURNING id
                """,
                (
                    email,
                    full_name,
                    hash_password(password),
                ),
            )

            result = cursor.fetchone()

            if result is None:
                raise SystemExit("Account already exists")

            record_security_event(
                cursor,
                result[0],
                "identity.administrator_created",
                "success",
            )

    print("[PASS] Administrator created successfully")


if __name__ == "__main__":
    main()
