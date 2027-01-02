#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

run_sql() {
    docker compose exec -T postgres \
        psql -X -v ON_ERROR_STOP=1 \
        -U carbon -d carbon_assurance "$@"
}

run_sql <<'SQL'
CREATE TABLE IF NOT EXISTS assurance.schema_migrations (
    version TEXT PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
SQL

for migration in infrastructure/database/migrations/*.sql
do
    version="$(basename "$migration" .sql)"
    checksum="$(sha256sum "$migration" | cut -d ' ' -f 1)"

    if [[ ! "$version" =~ ^[0-9]+_[a-zA-Z0-9_]+$ ]]; then
        echo "[FAIL] Invalid migration filename"
        exit 1
    fi

    existing="$(run_sql -Atc \
        "SELECT checksum
         FROM assurance.schema_migrations
         WHERE version = '$version';" </dev/null)"

    if [ -n "$existing" ]; then
        if [ "$existing" != "$checksum" ]; then
            echo "[FAIL] Applied migration was modified: $version"
            exit 1
        fi

        echo "[SKIP] Already applied: $version"
        continue
    fi

    {
        echo "BEGIN;"
        cat "$migration"
        printf "\nINSERT INTO assurance.schema_migrations "
        printf "(version, checksum) VALUES ('%s', '%s');\n" \
            "$version" "$checksum"
        echo "COMMIT;"
    } | run_sql

    echo "[PASS] Applied migration: $version"
done

echo "[PASS] Database migrations completed"
