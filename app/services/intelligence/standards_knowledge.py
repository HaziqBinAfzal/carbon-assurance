"""Versioned and integrity-checked standards knowledge.

Unreviewed material must never become authoritative
regulatory context.
"""

import hashlib
import json

from pathlib import Path
from urllib.parse import urlsplit

from app.services.compliance.standards import (
    STANDARDS,
    CATALOG_VERSION,
)

KNOWLEDGE_VERSION = "veridian-knowledge-v1"

MAX_REPOSITORY_BYTES = 2 * 1024 * 1024
MAX_PASSAGE_LENGTH = 6000
MAX_PASSAGES = 256

REQUIRED_FIELDS = frozenset({
    "passage_id",
    "source_id",
    "source_url",
    "document_version",
    "section",
    "text",
    "sha256",
    "review_status",
    "reviewed_by",
    "reviewed_at",
})


def reject_duplicates(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")

        result[key] = value

    return result


def passage_digest(passage):
    content = {
        key: value
        for key, value in passage.items()
        if key != "sha256"
    }

    encoded = json.dumps(
        content,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def validate_passage(passage):
    if not isinstance(passage, dict):
        raise ValueError("Invalid passage")

    if set(passage) != REQUIRED_FIELDS:
        raise ValueError("Invalid passage fields")

    if not all(
        isinstance(value, str)
        for value in passage.values()
    ):
        raise ValueError("Invalid passage field type")

    if passage["source_id"] not in STANDARDS:
        raise ValueError("Unknown standards source")

    if not all(
        passage[key].strip()
        for key in (
            "passage_id",
            "document_version",
            "section",
            "text",
        )
    ):
        raise ValueError("Incomplete passage metadata")

    if len(passage["text"]) > MAX_PASSAGE_LENGTH:
        raise ValueError("Passage exceeds size limit")

    url = urlsplit(passage["source_url"])

    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.port not in (None, 443)
    ):
        raise ValueError("Invalid source URL")

    official_url = STANDARDS[
        passage["source_id"]
    ].get("url")

    if passage["source_url"] != official_url:
        raise ValueError("Source URL mismatch")

    if passage["review_status"] not in {
        "PENDING",
        "REVIEWED",
    }:
        raise ValueError("Invalid review status")

    if passage["review_status"] == "REVIEWED":
        if not (
            passage["reviewed_by"].strip()
            and passage["reviewed_at"].strip()
        ):
            raise ValueError("Missing review provenance")

        from datetime import datetime

        reviewed_at = datetime.fromisoformat(
            passage["reviewed_at"]
        )

        if reviewed_at.tzinfo is None:
            raise ValueError("Review timezone required")

    if passage_digest(passage) != passage["sha256"]:
        raise ValueError("Passage integrity mismatch")

    return dict(passage)


def load_repository(path):
    path = Path(path)

    with path.open("rb") as stream:
        raw = stream.read(MAX_REPOSITORY_BYTES + 1)

    if len(raw) > MAX_REPOSITORY_BYTES:
        raise ValueError("Knowledge repository too large")

    data = json.loads(
        raw,
        object_pairs_hook=reject_duplicates,
    )

    if not isinstance(data, dict):
        raise ValueError("Invalid repository")

    if set(data) != {
        "knowledge_version",
        "catalog_version",
        "passages",
    }:
        raise ValueError("Invalid repository fields")

    if data["knowledge_version"] != KNOWLEDGE_VERSION:
        raise ValueError("Unsupported knowledge version")

    if data["catalog_version"] != CATALOG_VERSION:
        raise ValueError("Standards catalog version mismatch")

    passages = data["passages"]

    if (
        not isinstance(passages, list)
        or len(passages) > MAX_PASSAGES
    ):
        raise ValueError("Invalid passages collection")

    validated = [
        validate_passage(item)
        for item in passages
    ]

    ids = [item["passage_id"] for item in validated]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate passage ID")

    return validated


def retrieve_reviewed_passages(
    passages,
    standards_context,
):
    source_ids = {
        item["source_id"]
        for item in standards_context["references"]
    }

    selected = []

    for item in passages:
        passage = validate_passage(item)

        if (
            passage["source_id"] in source_ids
            and passage["review_status"] == "REVIEWED"
        ):
            selected.append(passage)

    return {
        "knowledge_version": KNOWLEDGE_VERSION,
        "catalog_version": CATALOG_VERSION,
        "status": (
            "REVIEWED_CONTEXT_AVAILABLE"
            if selected
            else "NO_REVIEWED_CONTEXT"
        ),
        "passages": selected,
        "passage_count": len(selected),
        "legal_compliance": "NOT_DETERMINED",
        "human_review_required": True,
    }
