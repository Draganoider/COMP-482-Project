"""Checks on the map app's committed data file, results/app/network.json (issues #36 and #37).

The app draws this file as it is, so it must agree with itself: the routes add up to the max flow
and to every road's flow, the minimum cut has the max flow's capacity, and every route runs along
roads that carry flow. Rerun `python experiments/export_app_data.py` if one of these fails.
"""

import json
from collections import Counter
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "results" / "app" / "network.json"


@pytest.fixture(scope="module")
def data():
    if not DATA.exists():
        pytest.skip("results/app/network.json has not been generated")
    return json.loads(DATA.read_text(encoding="utf-8"))


def test_routes_add_up_to_the_max_flow(data):
    meta = data["meta"]
    assert sum(p["cars_per_hour"] for p in data["paths"]) == meta["max_flow"]
    assert meta["paths"] == len(data["paths"])


def test_routes_add_up_to_every_roads_flow(data):
    # There are no cycles in this flow, so the routes alone carry every road's flow.
    assert data["meta"]["cycles_removed"] == 0
    used = Counter()
    for p in data["paths"]:
        for road in p["roads"]:
            used[road] += p["cars_per_hour"]
    for road in data["roads"]:
        assert used[road["id"]] == road["flow"]


def test_minimum_cut(data):
    cut = [r for r in data["roads"] if r["min_cut"]]
    meta = data["meta"]
    assert len(cut) == meta["min_cut_roads"]
    assert sum(r["capacity"] for r in cut) == meta["min_cut_capacity"] == meta["max_flow"]
    assert all(r["flow"] == r["capacity"] for r in cut)


def test_routes_follow_connected_roads_with_flow(data):
    roads = {r["id"]: r for r in data["roads"]}
    for p in data["paths"]:
        chain = [roads[e] for e in p["roads"]]
        assert chain[0]["from"] == p["home"] and chain[-1]["to"] == p["exit"]
        for a, b in zip(chain, chain[1:], strict=False):
            assert a["to"] == b["from"]
        assert all(r["flow"] > 0 for r in chain)
        assert len(p["timestamps"]) == len(p["path"])


def test_homes_and_exits_balance(data):
    meta = data["meta"]
    assert sum(h["cars_per_hour"] for h in data["homes"]) == meta["max_flow"]
    assert sum(x["cars_per_hour"] for x in data["exits"]) == meta["max_flow"]
    assert (len(data["homes"]), len(data["exits"])) == (meta["homes"], meta["exits"])
