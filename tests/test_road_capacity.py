
"""Tests for the estimated road-capacity model."""

import pytest

from evac.edmonds_karp import edmonds_karp
from evac.network import FlowNetwork
from experiments.road_capacity import (
    assign_capacity,
    conservative_lane_count,
    directional_lane_estimate,
    estimate_capacity,
    estimate_signalized_capacity,
    signalized_approach_estimate,
)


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


def test_estimate_signalized_capacity():
    # One lane, 50% effective green time.
    assert estimate_signalized_capacity(1) == 950

    # Two directional lanes.
    assert estimate_signalized_capacity(2) == 1900

    # Reduced saturation flow adjustment.
    assert estimate_signalized_capacity(
        1,
        adjustment_factor=0.8,
    ) == 760


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"lanes_per_direction": 0}, "Lane count"),
        ({"lanes_per_direction": -1}, "Lane count"),
        ({"lanes_per_direction": 1, "saturation_flow_per_lane": 0}, "Saturation flow"),
        ({"lanes_per_direction": 1, "green_ratio": 0}, "Green ratio"),
        ({"lanes_per_direction": 1, "green_ratio": 1.5}, "Green ratio"),
        ({"lanes_per_direction": 1, "adjustment_factor": 0}, "Adjustment factor"),
        ({"lanes_per_direction": 1, "adjustment_factor": 1.5}, "Adjustment factor"),
    ],
)
def test_invalid_signalized_capacity_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        estimate_signalized_capacity(**kwargs)


@pytest.mark.parametrize(
    ("lanes", "expected"),
    [
        (["6", "5", "4"], 4),
        (["2", "3"], 2),
        ("4", 4),
        (3, 3),
        (None, None),
        ([], None),
        (["unknown", "3"], 3),
        (["unknown"], None),
        (0, None),
        (-1, None),
        (True, None),
    ],
)
def test_conservative_lane_count(lanes, expected):
    assert conservative_lane_count(lanes) == expected

def test_signalized_intersection_capacity_limit():
    network = FlowNetwork()

    network.add_edge("road_1", "signal_in", 100)
    network.add_edge("road_2", "signal_in", 100)

    # Shared intersection capacity constraint.
    network.add_edge("signal_in", "signal_out", 120)
    network.add_edge("signal_out", "exit", 300)

    network = network.with_super_terminals(
        sources=["road_1", "road_2", "signal_in"],
        sinks=["exit"],
    )

    result = edmonds_karp(network, "s", "t")

    assert result.value == 120


@pytest.mark.parametrize(
    ("road_data", "expected"),
    [
        ({"lanes": "4", "oneway": False}, (2, "reported")),
        ({"lanes": "2", "oneway": True}, (2, "reported")),
        ({"lanes": ["6", "5", "4"], "oneway": False}, (2, "multiple_values")),
        ({"lanes": ["2", "3"], "oneway": False}, (1, "multiple_values")),
        ({"oneway": False}, (1, "assumed")),
        ({"oneway": True}, (1, "assumed")),
        ({"lanes": "unknown", "oneway": False}, (1, "assumed")),
    ],
)
def test_directional_lane_estimate(road_data, expected):
    assert directional_lane_estimate(road_data) == expected


@pytest.mark.parametrize(
    ("road_data", "expected_capacity", "expected_quality"),
    [
        ({"lanes": "4", "oneway": False}, 1900, "reported"),
        ({"lanes": "2", "oneway": True}, 1900, "reported"),
        ({"oneway": False}, 950, "assumed"),
        ({"lanes": ["2", "3"], "oneway": False}, 950, "multiple_values"),
    ],
)
def test_signalized_approach_estimate(
    road_data, expected_capacity, expected_quality
):
    result = signalized_approach_estimate(road_data)

    assert result["capacity"] == expected_capacity
    assert result["lane_quality"] == expected_quality
    assert result["method"] == "fhwa_simplified_signalized_approach"
    assert result["calibration"] == "assumed_operating_conditions"


def test_signalized_approach_green_ratio():
    result = signalized_approach_estimate(
        {"lanes": "2", "oneway": True},
        green_ratio=0.4,
    )

    assert result["capacity"] == 1520
    assert result["green_ratio"] == 0.4
