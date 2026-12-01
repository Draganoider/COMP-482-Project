
"""Estimated road capacities for the Pacific Palisades network."""

TEST_CAPACITY_PER_LANE = 800


def estimate_capacity(lanes_per_direction):
    return lanes_per_direction * TEST_CAPACITY_PER_LANE


def assign_capacity(data):
    lanes = data.get("lanes")
    oneway = data.get("oneway", False)

    # Use a default when lane information is missing.
    if lanes is None:
        total_lanes = 2 if not oneway else 1

    elif isinstance(lanes, str) and lanes.isdigit():
        total_lanes = int(lanes)

    elif isinstance(lanes, int):
        total_lanes = lanes

    else:
        # Ambiguous lane values use the same defaults.
        total_lanes = 2 if not oneway else 1

    # Estimate lanes available in each direction.
    if oneway:
        directional_lanes = total_lanes
    else:
        directional_lanes = max(1, total_lanes // 2)

    return estimate_capacity(directional_lanes)
