from decimal import Decimal

import pytest

from app.services.analytics.benchmark_model import (
    intensity,
    compare,
)
from app.services.analytics.benchmark_data import (
    generate_peers,
)


def test_intensity():

    assert intensity(620, 2000) == Decimal("0.31")


@pytest.mark.parametrize("emissions,production", [
    (620, 0),
    (-10, 2000),
    (620, -1),
    ("NaN", 2000),
])
def test_invalid_intensity(emissions, production):

    with pytest.raises(ValueError):

        intensity(emissions, production)


def test_peer_dataset():

    peers = generate_peers()

    assert len(peers) == 30

    assert len({row["id"] for row in peers}) == 30

    assert all(row["simulated"] for row in peers)

    assert peers == generate_peers()


def test_above_upper_quartile():

    result = compare(
        0.50,
        [0.10, 0.20, 0.25, 0.30, 0.40]
    )

    assert result["classification"] == "above_upper_quartile"
    assert result["intensity_percentile"] == 100
    assert result["severity"] == "medium"


def test_below_median():

    result = compare(
        0.10,
        [0.15, 0.20, 0.25, 0.30, 0.40]
    )

    assert result["classification"] == "at_or_below_median"
    assert result["severity"] is None


def test_percentile_ties():

    result = compare(
        0.25,
        [0.10, 0.25, 0.25, 0.30, 0.40]
    )

    assert result["intensity_percentile"] == 40


def test_insufficient_peers():

    with pytest.raises(ValueError):

        compare(0.30, [0.20, 0.25])
