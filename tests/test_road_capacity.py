
"""Tests for the estimated road-capacity model."""

import pytest

from experiments.road_capacity import assign_capacity, estimate_capacity


def test_estimate_capacity():
    assert estimate_capacity(1) == 800
    assert estimate_capacity(2) == 1600
    assert estimate_capacity(3) == 2400


@pytest.mark.parametrize(
    ("road", "expected"),
    [
        ({"lanes": "2", "oneway": False}, 800),
        ({"lanes": "2", "oneway": True}, 1600),
        ({"lanes": "4", "oneway": False}, 1600),
        ({"lanes": "3", "oneway": False}, 800),
        ({"lanes": 3, "oneway": True}, 2400),
        ({"oneway": False}, 800),
        ({"oneway": True}, 800),
        ({"lanes": ["2", "3"], "oneway": False}, 800),
        ({"lanes": ["2", "3"], "oneway": True}, 800),
    ],
)
def test_assign_capacity(road, expected):
    assert assign_capacity(road) == expected
