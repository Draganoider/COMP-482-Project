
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

def estimate_signalized_capacity(
    lanes_per_direction,
    saturation_flow_per_lane=1900,
    green_ratio=0.5,
    adjustment_factor=1.0,
):
    """Estimate signalized approach capacity using assumed traffic conditions."""
    if lanes_per_direction < 1:
        raise ValueError("Lane count must be positive")

    if saturation_flow_per_lane <= 0:
        raise ValueError("Saturation flow must be positive")

    if not 0 < green_ratio <= 1:
        raise ValueError("Green ratio must be between 0 and 1")

    if not 0 < adjustment_factor <= 1:
        raise ValueError("Adjustment factor must be between 0 and 1")

    capacity = (
        lanes_per_direction
        * saturation_flow_per_lane
        * green_ratio
        * adjustment_factor
    )

    return round(capacity)

def conservative_lane_count(lanes):

    if isinstance(lanes, int) and not isinstance(lanes, bool):
        return lanes if lanes > 0 else None

    if isinstance(lanes, str):
        return int(lanes) if lanes.isdigit() and int(lanes) > 0 else None

    if isinstance(lanes, list):
        values = [
            int(value)
            for value in lanes
            if str(value).isdigit() and int(value) > 0
        ]
        return min(values) if values else None

    return None


def directional_lane_estimate(data):
    """Return estimated directional lanes and the data-quality category."""
    raw_lanes = data.get("lanes")
    oneway = data.get("oneway", False)

    if raw_lanes is None:
        total_lanes = 1 if oneway else 2
        quality = "assumed"

    else:
        total_lanes = conservative_lane_count(raw_lanes)

        if total_lanes is None:
            total_lanes = 1 if oneway else 2
            quality = "assumed"
        elif isinstance(raw_lanes, list):
            quality = "multiple_values"
        else:
            quality = "reported"

    if oneway:
        directional_lanes = total_lanes
    else:
        directional_lanes = max(1, total_lanes // 2)

    return directional_lanes, quality


def signalized_approach_estimate(
    road_data,
    green_ratio=0.5,
    saturation_flow_per_lane=1900,
):
    """Estimate signalized approach capacity with assumption metadata."""
    directional_lanes, lane_quality = directional_lane_estimate(road_data)

    capacity = estimate_signalized_capacity(
        lanes_per_direction=directional_lanes,
        saturation_flow_per_lane=saturation_flow_per_lane,
        green_ratio=green_ratio,
    )

    return {
        "capacity": capacity,
        "directional_lanes": directional_lanes,
        "lane_quality": lane_quality,
        "green_ratio": green_ratio,
        "saturation_flow_per_lane": saturation_flow_per_lane,
        "method": "fhwa_simplified_signalized_approach",
        "calibration": "assumed_operating_conditions",
    }
