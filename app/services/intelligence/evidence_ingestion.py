import csv
import hashlib
import io
import re

from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext
from time import perf_counter

from app.services.emissions.calculator import calculate_tonnes


MAX_BYTES = 1024 * 1024

FIELDS = (
    "facility",
    "period",
    "activity_type",
    "quantity",
    "unit",
    "factor_kg_co2e_per_unit",
    "reported_tco2e",
)


class EvidenceValidationError(ValueError):
    pass


def parse_number(value, field):
    value = value.strip()

    if not re.fullmatch(
        r"[0-9]{1,15}(?:\.[0-9]{1,9})?",
        value,
    ):
        raise EvidenceValidationError(
            f"Invalid numerical value: {field}"
        )

    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise EvidenceValidationError(
            f"Invalid number: {field}"
        ) from exc

    if not number.is_finite() or number < 0:
        raise EvidenceValidationError(
            f"Invalid numerical range: {field}"
        )

    return number


def _parse_energy_csv(
    raw: bytes,
    *,
    activity_type: str,
    scope: int,
) -> dict:
    """Validate energy evidence without calculation."""

    if not isinstance(raw, bytes):
        raise EvidenceValidationError(
            "Evidence must contain bytes"
        )

    if not raw or len(raw) > MAX_BYTES:
        raise EvidenceValidationError(
            "Evidence must contain 1 to 1048576 bytes"
        )

    try:
        content = raw.decode("utf-8-sig")

        if "\x00" in content:
            raise EvidenceValidationError(
                "Binary content is not permitted"
            )

        reader = csv.reader(
            io.StringIO(content, newline=""),
            strict=True,
        )

        header = next(reader, None)

        if header != list(FIELDS):
            raise EvidenceValidationError(
                "Unexpected CSV schema"
            )

        values = next(reader, None)

        if values is None or len(values) != len(FIELDS):
            raise EvidenceValidationError(
                "Exactly one complete evidence row is required"
            )

        if next(reader, None) is not None:
            raise EvidenceValidationError(
                "Multiple evidence rows are not yet supported"
            )

        row = dict(zip(FIELDS, values))

    except (UnicodeDecodeError, csv.Error) as exc:
        raise EvidenceValidationError(
            "Invalid UTF-8 CSV evidence"
        ) from exc

    facility = row["facility"].strip()
    period = row["period"].strip()

    if not facility or len(facility) > 200:
        raise EvidenceValidationError(
            "Invalid facility name"
        )

    if any(ord(c) < 32 for c in facility):
        raise EvidenceValidationError(
            "Invalid facility characters"
        )

    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", period):
        raise EvidenceValidationError(
            "Period must use YYYY-MM"
        )

    try:
        datetime.strptime(period, "%Y-%m")
    except ValueError as exc:
        raise EvidenceValidationError(
            "Invalid reporting period"
        ) from exc

    if row["activity_type"].strip() != activity_type:
        raise EvidenceValidationError(
            ("Only electricity evidence is supported" if scope == 2 else "Expected natural gas evidence")
        )

    if row["unit"].strip() != "kWh":
        raise EvidenceValidationError(
            ("Electricity quantity must use kWh" if scope == 2 else "Natural gas quantity must use kWh")
        )

    quantity = parse_number(
        row["quantity"], "quantity"
    )

    factor = parse_number(
        row["factor_kg_co2e_per_unit"],
        "emissions_factor",
    )

    reported = parse_number(
        row["reported_tco2e"],
        "reported_emissions",
    )

    return {
        "facility": facility,
        "period": period,
        "quantity": quantity,
        "factor": factor,
        "reported": reported,
    }


def validate_electricity_csv(raw: bytes) -> dict:
    return _parse_energy_csv(
        raw,
        activity_type="electricity",
        scope=2,
    )


def validate_natural_gas_csv(raw: bytes) -> dict:
    return _parse_energy_csv(
        raw,
        activity_type="natural_gas",
        scope=1,
    )


def _verify_energy_csv(
    raw: bytes,
    *,
    activity_type: str,
    scope: int,
    workflow_id: str,
) -> dict:
    started = perf_counter()
    trace = []

    def record(stage, status, result, start):
        trace.append({
            "stage": stage,
            "status": status,
            "result": result,
            "duration_ms": round(
                (perf_counter() - start) * 1000, 3
            ),
        })

    step = perf_counter()

    if not raw or len(raw) > MAX_BYTES:
        raise EvidenceValidationError(
            "Evidence must contain 1 to 1048576 bytes"
        )

    digest = hashlib.sha256(raw).hexdigest()

    record(
        "evidence_integrity",
        "completed",
        {
            "sha256": digest,
            "size_bytes": len(raw),
            "authenticity_verified": False,
        },
        step,
    )

    step = perf_counter()

    evidence = _parse_energy_csv(
        raw,
        activity_type=activity_type,
        scope=scope,
    )

    facility = evidence["facility"]
    period = evidence["period"]
    quantity = evidence["quantity"]
    factor = evidence["factor"]
    reported = evidence["reported"]

    record(
        "schema_validation",
        "passed",
        {
            "facility": facility,
            "period": period,
            "activity_type": activity_type,
            "unit": "kWh",
            "scope": scope,
        },
        step,
    )

    step = perf_counter()

    with localcontext() as context:
        context.prec = 64

        calculated = calculate_tonnes(
            quantity, factor
        )

        difference = calculated - reported

        percentage = (
            difference / calculated * Decimal("100")
            if calculated > 0
            else None
        )

        percentage_text = (
            format(percentage, ".6f")
            if percentage is not None
            else None
        )

    record(
        "emissions_calculation",
        "completed",
        {
            "engine": "calculate_tonnes",
            "formula": "quantity * factor / 1000",
            "quantity_kwh": format(quantity, "f"),
            "factor_kg_co2e_per_kwh": format(factor, "f"),
            "calculated_tco2e": format(calculated, "f"),
        },
        step,
    )

    step = perf_counter()

    if difference > 0:
        finding = "understatement"
    elif difference < 0:
        finding = "overstatement"
    else:
        finding = "consistent"

    record(
        "claim_comparison",
        "passed" if difference == 0 else "flagged",
        {
            "finding": finding,
            "reported_tco2e": format(reported, "f"),
            "calculated_tco2e": format(calculated, "f"),
            "difference_tco2e": format(difference, "f"),
            "difference_percent_of_calculated":
                percentage_text,
        },
        step,
    )

    step = perf_counter()

    record(
        "assurance_review",
        "pending",
        {
            "factor_status": "user_supplied_unverified",
            "source_authenticity": "not_verified",
            "independent_assurance": "not_granted",
            "regulatory_compliance": "not_determined",
        },
        step,
    )

    return {
        "schema_version": "veridian-verification-v1",
        "workflow": workflow_id,
        "status": (
            "consistent"
            if difference == 0
            else "discrepancy_detected"
        ),
        "evidence_sha256": digest,
        "facility": facility,
        "period": period,
        "scope": scope,
        "quantity_kwh": format(quantity, "f"),
        "factor_kg_co2e_per_kwh": format(factor, "f"),
        "factor_status": "user_supplied_unverified",
        "calculated_tco2e": format(calculated, "f"),
        "reported_tco2e": format(reported, "f"),
        "difference_tco2e": format(difference, "f"),
        "difference_percent_of_calculated":
            percentage_text,
        "finding": finding,
        "independent_assurance": "not_granted",
        "regulatory_compliance": "not_determined",
        "credit_deductions_applied": False,
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }


def verify_electricity_csv(raw: bytes) -> dict:
    """Verify purchased electricity emissions."""
    return _verify_energy_csv(
        raw,
        activity_type="electricity",
        scope=2,
        workflow_id="scope2_electricity_verification",
    )


def verify_natural_gas_csv(raw: bytes) -> dict:
    """Calculate direct stationary combustion emissions.

    Organizational control and factor authenticity
    require independent supporting evidence.
    """
    result = _verify_energy_csv(
        raw,
        activity_type="natural_gas",
        scope=1,
        workflow_id="scope1_natural_gas_verification",
    )

    result["organizational_boundary"] = "user_asserted"
    result["organizational_boundary_verified"] = False
    result["emission_source"] = "stationary_combustion"

    result["execution_trace"][-1]["result"].update({
        "organizational_boundary": "user_asserted",
        "organizational_boundary_verified": False,
    })

    return result
