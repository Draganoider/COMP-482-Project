"""Layer 1's committed results still follow from the code.

Layer 1 (max flow, min cut and the what-ifs on the Pacific Palisades network) is what the final
report is graded on; layers 2 and 3 only extend it. These tests recompute the baseline on the
committed road snapshot and check it against the committed result files, so a change that moves
any layer 1 number fails here instead of silently disagreeing with the report.

Only the baseline max flow and min cut are recomputed, which takes a second or two. The full
re-solves behind E2 and E3 are checked by rerunning those experiments (README, issue #29).
"""

import csv
import sys
from pathlib import Path

import pytest

from evac.edmonds_karp import edmonds_karp
from evac.ford_fulkerson import ford_fulkerson
from evac.min_cut import min_cut

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
sys.path.insert(0, str(ROOT / "experiments"))

import evacuation_network  # noqa: E402

BASELINE_MAX_FLOW = 45600  # cars/hour; findings.md, E1–E3 entries (33-exit model)
BASELINE_CUT_ROADS = 55


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture(scope="module")
def baseline():
    network, s, t = evacuation_network.build_evacuation_network()
    result = edmonds_karp(network, s, t)
    return network, s, t, result, min_cut(network, result, s)


def test_both_algorithms_give_the_recorded_max_flow(baseline):
    network, s, t, result, _cut = baseline
    assert result.value == BASELINE_MAX_FLOW
    assert ford_fulkerson(network, s, t).value == BASELINE_MAX_FLOW


def test_min_cut_matches_the_recorded_cut(baseline):
    *_, cut = baseline
    assert cut.capacity == BASELINE_MAX_FLOW
    assert len(cut.cut_edges) == BASELINE_CUT_ROADS


def test_e1_palisades_row_matches(baseline):
    network, *_ = baseline
    (row,) = read_csv(RESULTS / "e1" / "e1_palisades.csv")
    assert int(row["max_flow"]) == BASELINE_MAX_FLOW
    assert (int(row["nodes"]), int(row["edges"])) == (network.num_nodes, network.num_edges)


@pytest.mark.parametrize("path", ["e2/e2_road_closures.csv", "e3/e3_widening_gains.csv"])
def test_e2_e3_mark_the_same_min_cut_roads(baseline, path):
    *_, cut = baseline
    rows = read_csv(RESULTS / path)
    marked = {int(r["road_id"]) for r in rows if r["in_min_cut"] == "True"}
    assert marked == set(cut.cut_edges)


def test_e2_baseline_and_closure_losses_are_consistent():
    rows = read_csv(RESULTS / "e2" / "e2_road_closures.csv")
    for r in rows:
        assert int(r["capacity_lost"]) + int(r["new_max_flow"]) == BASELINE_MAX_FLOW
    # H2's first clause, as recorded: every min-cut road's closure lowers the flow.
    assert all(int(r["capacity_lost"]) > 0 for r in rows if r["in_min_cut"] == "True")


def test_app_data_is_the_same_baseline(baseline):
    import json

    *_, cut = baseline
    meta = json.loads((RESULTS / "app" / "network.json").read_text())["meta"]
    assert meta["max_flow"] == BASELINE_MAX_FLOW
    assert meta["min_cut_roads"] == len(cut.cut_edges)
