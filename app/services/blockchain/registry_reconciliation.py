"""Cross-registry reconciliation for controlled test datasets."""

import re

IDENTIFIER = re.compile(r"[A-Z0-9][A-Z0-9_-]{2,79}")


def reconcile(registries):
    if not isinstance(registries, dict) or len(registries) < 2:
        raise ValueError("At least two registries required")

    origins = {}
    checked = 0

    for registry, records in registries.items():
        if not isinstance(records, list):
            raise ValueError("Invalid registry dataset")

        for record in records:
            project = record["project_id"]
            vintage = record["vintage"]

            if not isinstance(project, str) or not IDENTIFIER.fullmatch(project):
                raise ValueError("Invalid project identifier")

            if type(vintage) is not int or not 2000 <= vintage <= 2100:
                raise ValueError("Invalid vintage")

            if record["status"] not in {"ACTIVE", "RETIRED"}:
                raise ValueError("Invalid credit status")

            key = (project, vintage)

            origins.setdefault(key, set()).add(registry)
            checked += 1

    conflicts = [
        {
            "project_id": project,
            "vintage": vintage,
            "registries": sorted(sources),
        }
        for (project, vintage), sources in sorted(origins.items())
        if len(sources) > 1
    ]

    return {
        "registries_checked": len(registries),
        "records_checked": checked,
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
        "decision": "BLOCK" if conflicts else "NO_CONFLICT_FOUND",
        "simulated": True,
        "external_double_counting": "not_determined",
        "ledger_mutated": False,
    }
