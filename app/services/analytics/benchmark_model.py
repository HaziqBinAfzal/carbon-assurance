from decimal import Decimal

import numpy as np


def intensity(emissions, production):

    emissions = Decimal(str(emissions))
    production = Decimal(str(production))

    if (
        not emissions.is_finite()
        or not production.is_finite()
        or emissions < 0
        or production <= 0
    ):
        raise ValueError("Invalid benchmark inputs")

    return emissions / production


def compare(company_intensity, peers):

    company = float(company_intensity)

    values = np.asarray(peers, dtype=float)

    if values.ndim != 1 or len(values) < 5:
        raise ValueError("Insufficient comparable peers")

    if (
        not np.isfinite(values).all()
        or not np.isfinite(company)
        or np.any(values < 0)
        or company < 0
    ):
        raise ValueError("Invalid intensity values")

    q1, median, q3 = np.percentile(
        values, [25, 50, 75]
    )

    percentile = float(
        (
            np.sum(values < company)
            + 0.5 * np.sum(values == company)
        ) / len(values) * 100
    )

    deviation = (
        (company - median) / median * 100
        if median > 0 else None
    )

    if company > q3:
        classification = "above_upper_quartile"
        severity = "medium"

    elif company > median:
        classification = "above_median"
        severity = "low"

    else:
        classification = "at_or_below_median"
        severity = None

    return {
        "company_intensity": round(company, 8),
        "peer_count": int(len(values)),
        "peer_minimum": round(float(values.min()), 8),
        "peer_q1": round(float(q1), 8),
        "peer_median": round(float(median), 8),
        "peer_mean": round(float(values.mean()), 8),
        "peer_q3": round(float(q3), 8),
        "peer_maximum": round(float(values.max()), 8),
        "intensity_percentile": round(percentile, 4),
        "deviation_from_median_pct": (
            round(float(deviation), 4)
            if deviation is not None else None
        ),
        "classification": classification,
        "severity": severity,
        "higher_intensity_is_worse": True,
        "unit": "tCO2e per tonne of production",
        "simulated": True,
    }
