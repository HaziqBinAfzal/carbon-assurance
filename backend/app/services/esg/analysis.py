"""Evidence-based ESG claim screening and peer comparison."""

import hashlib
import json
import math
import re
import statistics


CLAIM_PATTERN = re.compile(
    r"\bscope\s*([123])\s+"
    r"(?:ghg\s+)?emissions\s*"
    r"(?:(?:were|are|of|totaled|totalled)\s+|[:=]\s*)?"
    r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)"
    r"\s*(kg|tonnes?|tons?|t)\s*"
    r"(?:of\s+)?co[₂2]e\b",
    re.IGNORECASE,
)


def nonnegative(value):
    value = float(value)

    if not math.isfinite(value) or value < 0:
        raise ValueError("Expected finite nonnegative value")

    return value


def extract_claims(text):
    claims = []

    for match in CLAIM_PATTERN.finditer(text):
        scope, amount, unit = match.groups()

        amount = nonnegative(amount.replace(",", ""))

        # Ambiguous 'tons' are not automatically converted.
        if unit.lower() in {"ton", "tons"}:
            continue

        kg = amount if unit.lower() == "kg" else amount * 1000

        if not math.isfinite(kg):
            continue

        claims.append({
            "scope": int(scope),
            "claimed_kg_co2e": kg,
            "source_text": match.group(),
            "character_start": match.start(),
            "character_end": match.end(),
        })

    return claims


def compare_claim(claimed, reference, threshold=10):
    claimed = nonnegative(claimed)
    reference = nonnegative(reference)
    threshold = nonnegative(threshold)

    difference = reference - claimed

    percentage = (
        difference / reference * 100
        if reference > 0 else None
    )

    flagged = (
        abs(percentage) > threshold
        if percentage is not None
        else claimed != reference
    )

    return {
        "claimed_kg_co2e": claimed,
        "reference_kg_co2e": reference,
        "difference_kg_co2e": difference,
        "difference_percent": percentage,
        "threshold_percent": threshold,
        "review_required": flagged,
        "direction": (
            "underreported" if difference > 0
            else "overreported" if difference < 0
            else "matched"
        ),
        "greenwashing_proven": False,
    }


def analyze_report(text, references, *, use_nlp=False):
    claims = extract_claims(text)
    extraction = {"status": "disabled", "model_claims_added": 0}
    if use_nlp:
        from app.services.esg.nlp import extract_hybrid
        claims, extraction = extract_hybrid(text, claims)

    results = []

    for claim in claims:
        scope = str(claim["scope"])

        if scope not in references:
            results.append({
                **claim,
                "status": "insufficient_evidence",
            })
            continue

        comparison = compare_claim(
            claim["claimed_kg_co2e"],
            references[scope],
        )

        results.append({
            **claim,
            **comparison,
            "status": (
                "review_required"
                if comparison["review_required"]
                else "within_demonstration_threshold"
            ),
        })

    return {
        "method": (
            "qwen_grounded_hybrid"
            if extraction["status"] in {"completed", "completed_with_rejections"}
            else "rule_based_nlp"
        ),
        "extraction": extraction,
        "claims_extracted": len(claims),
        "claims": results,
        "review_required": any(
            r["status"] == "review_required"
            for r in results
        ),
        "assessment_status": (
            "screened" if results
            else "no_supported_claims_extracted"
        ),
        "assurance_granted": False,
        "limitations": [
            "Supported quantitative Scope 1, 2 and 3 claims only",
            "Reporting period and organizational boundary require review",
            "Discrepancies are not proof of intentional greenwashing",
            "Extraction is not proof of completeness or factual accuracy",
            "Source quotes are text evidence only; actual measurement verification is separate",
        ],
    }


def benchmark(company, peers):
    if len(peers) < 3:
        raise ValueError("At least three peers required")

    records = [company, *peers]

    for record in records:
        for field in ("sector", "period", "activity_unit", "scope"):
            if record[field] != company[field]:
                raise ValueError(
                    f"Incompatible benchmark field: {field}"
                )

    def intensity(record):
        emissions = nonnegative(record["emissions_kg"])
        activity = nonnegative(record["activity"])

        if activity == 0:
            raise ValueError("Activity must be positive")

        result = emissions / activity

        if not math.isfinite(result):
            raise ValueError("Invalid emissions intensity")

        return result

    company_intensity = intensity(company)

    peer_values = [intensity(peer) for peer in peers]

    median = statistics.median(peer_values)

    return {
        "sector": company["sector"],
        "period": company["period"],
        "scope": company["scope"],
        "activity_unit": company["activity_unit"],
        "company_intensity": company_intensity,
        "peer_median_intensity": median,
        "peer_mean_intensity": statistics.mean(peer_values),
        "peer_count": len(peer_values),
        "difference_from_median_percent": (
            (company_intensity - median) / median * 100
            if median > 0 else None
        ),
        "peer_intensities": peer_values,
        "benchmark_source": "user_supplied_peer_dataset",
        "dataset_sha256": hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest(),
        "provenance_status": "user_supplied_not_independently_verified",
        "independently_verified": False,
    }
