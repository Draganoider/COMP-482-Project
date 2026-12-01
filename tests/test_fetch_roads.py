from unittest.mock import call, patch

import networkx as nx
import pytest
from requests.exceptions import ConnectionError, Timeout

from experiments import fetch_roads as f


def test_download_success():
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2)

    with patch.object(f.ox, "graph_from_point", return_value=graph) as download:
        with patch.object(f.time, "sleep") as sleep:
            result = f.download_roads(f.center)

    assert result is graph
    download.assert_called_once_with(
        f.center, dist=3000, network_type="drive"
    )
    sleep.assert_not_called()


@pytest.mark.parametrize("error", [Timeout, ConnectionError])
def test_download_recovers_after_failure(error):
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2)

    with patch.object(
        f.ox, "graph_from_point",
        side_effect=[error("Simulated failure"), graph],
    ) as download:
        with patch.object(f.time, "sleep") as sleep:
            result = f.download_roads(f.center)

    assert result is graph
    assert download.call_count == 2
    sleep.assert_called_once_with(10)


@pytest.mark.parametrize("error", [Timeout, ConnectionError])
def test_download_retry_limit(error):
    with patch.object(
        f.ox, "graph_from_point",
        side_effect=error("Simulated failure"),
    ) as download:
        with patch.object(f.time, "sleep") as sleep:
            with pytest.raises(RuntimeError) as exc:
                f.download_roads(f.center)

    assert download.call_count == 3
    assert sleep.call_args_list == [call(10), call(20)]
    assert "palisades_roads_snapshot.graphml" in str(exc.value)
    assert isinstance(exc.value.__cause__, error)


def test_deadline_download_success():
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2)

    with patch.object(f.subprocess, "run") as run:
        with patch.object(f.ox, "load_graphml", return_value=graph):
            result = f.download_roads_with_deadline(f.center)

    assert result is graph
    assert run.call_count == 1
    assert run.call_args.kwargs["timeout"] == f.OVERPASS_DEADLINE
    assert run.call_args.kwargs["check"] is True


def test_deadline_expiration():
    error = f.subprocess.TimeoutExpired(
        cmd="download",
        timeout=f.OVERPASS_DEADLINE,
    )

    with patch.object(f.subprocess, "run", side_effect=error):
        with pytest.raises(RuntimeError) as exc:
            f.download_roads_with_deadline(f.center)

    assert "deadline" in str(exc.value)
    assert "palisades_roads_snapshot.graphml" in str(exc.value)
    assert exc.value.__cause__ is error


def test_deadline_process_failure():
    error = f.subprocess.CalledProcessError(
        returncode=1,
        cmd="download",
    )

    with patch.object(f.subprocess, "run", side_effect=error):
        with pytest.raises(RuntimeError) as exc:
            f.download_roads_with_deadline(f.center)

    assert "process failed" in str(exc.value)
    assert "palisades_roads_snapshot.graphml" in str(exc.value)
    assert exc.value.__cause__ is error
