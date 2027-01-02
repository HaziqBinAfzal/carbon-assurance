"""Validation and authorization for Fabric transaction requests."""

import hashlib
import json
import re

IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
SHA256 = re.compile(r"^[a-fA-F0-9]{64}$")

OPERATIONS = {
    "issue": ("operator", 4),
    "transfer": ("operator", 2),
    "retire": ("operator", 2),
    "verification": ("verifier", 9),
    "registry": ("registry", 7),
}


def identifier(value):
    if not IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid identifier")


def digest(value):
    if not SHA256.fullmatch(value):
        raise ValueError("Invalid SHA-256 digest")


def integer(value, minimum, maximum):
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError("Invalid integer")

    if not minimum <= int(value) <= maximum:
        raise ValueError("Integer outside supported range")


def validate(operation, arguments, signing_role):
    if operation not in OPERATIONS:
        raise ValueError("Unsupported operation")

    required_role, count = OPERATIONS[operation]

    if signing_role != required_role:
        raise PermissionError("Signing role not authorized")

    if not isinstance(arguments, list):
        raise ValueError("Arguments must be a list")

    if len(arguments) != count:
        raise ValueError("Invalid argument count")

    if any(
        not isinstance(value, str)
        or not value
        or len(value) > 2048
        or "\x00" in value
        for value in arguments
    ):
        raise ValueError("Invalid argument")

    if operation == "issue":
        for value in arguments:
            identifier(value)

    elif operation == "transfer":
        identifier(arguments[0])

    elif operation == "retire":
        identifier(arguments[0])

        if not 1 <= len(arguments[1].strip()) <= 500:
            raise ValueError("Invalid retirement reason")

    elif operation == "verification":
        identifier(arguments[0])
        identifier(arguments[2])
        integer(arguments[3], 1900, 9999)
        identifier(arguments[4])
        identifier(arguments[5])
        digest(arguments[6])
        integer(arguments[7], 1, 9223372036854775807)

        if arguments[8] not in ("true", "false"):
            raise ValueError("Invalid verification decision")

    elif operation == "registry":
        identifier(arguments[0])
        identifier(arguments[1])
        identifier(arguments[2])
        integer(arguments[3], 1900, 9999)
        identifier(arguments[4])
        digest(arguments[5])

        if arguments[6] not in (
            "ELIGIBLE", "ISSUED", "RETIRED"
        ):
            raise ValueError("Invalid registry status")


def request_digest(user_id, alias, operation, arguments):
    document = {
        "requested_by": str(user_id),
        "signer_alias": alias,
        "operation": operation,
        "arguments": arguments,
    }

    return hashlib.sha256(
        json.dumps(
            document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    ).hexdigest()
