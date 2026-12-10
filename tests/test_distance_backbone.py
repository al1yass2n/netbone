from __future__ import annotations

import math
import random

import networkx as nx
import pytest

import netbone as nb
from netbone.methods._distance_backbone import compute_distance_backbone
from netbone.methods.ultrametric_distance_backbone import (
    ULTRAMETRIC_DISTANCE_BACKBONE_METADATA,
)
from netbone.network import from_graph

METHODS = ("metric_distance_backbone", "ultrametric_distance_backbone")
KINDS = {
    "metric_distance_backbone": "metric",
    "ultrametric_distance_backbone": "ultrametric",
}


def _review_graph() -> nx.Graph:
    # Distances from the design review: A-C and B-C tie, B-D and C-E have
    # strictly shorter bottleneck detours, and B-D also a shorter sum detour.
    graph = nx.Graph()
    for source, target, distance in [
        ("A", "B", 1.0),
        ("D", "E", 1.0),
        ("B", "C", 2.0),
        ("A", "C", 2.0),
        ("C", "D", 3.0),
        ("C", "E", 4.0),
        ("B", "D", 6.0),
    ]:
        graph.add_edge(source, target, weight=distance)
    return graph


def _rows(result: nb.MethodResult) -> dict[tuple[object, object], dict[str, object]]:
    prefix = f"{result.method_name}_"
    rows = {}
    for row in result.statistics.to_dict(orient="records"):
        key = (row["source"], row["target"])
        rows[key] = {
            name.removeprefix(prefix): value
            for name, value in row.items()
            if name.startswith(prefix)
        }
    return rows


def _undirected_key(edge: tuple[object, object]) -> frozenset[object]:
    return frozenset(edge)


def _brute_force_shortest(
    graph: nx.Graph, kind: str
) -> dict[tuple[object, object], float]:
    """Shortest sum or bottleneck distance for every edge, from first principles."""

    shortest: dict[tuple[object, object], float] = {}
    if kind == "metric":
        lengths = dict(nx.all_pairs_dijkstra_path_length(graph, weight="distance"))
        for source, target in graph.edges():
            shortest[(source, target)] = lengths[source][target]
        return shortest
    levels = sorted({distance for _, _, distance in graph.edges(data="distance")})
    for source, target in graph.edges():
        for level in levels:
            allowed = graph.edge_subgraph(
                [(u, v) for u, v, d in graph.edges(data="distance") if d <= level]
            )
            if (
                source in allowed
                and target in allowed
                and nx.has_path(allowed, source, target)
            ):
                shortest[(source, target)] = level
                break
    return shortest


def _random_graph(seed: int, *, directed: bool, tied: bool) -> nx.Graph:
    rng = random.Random(seed)
    graph = nx.gnm_random_graph(25, 70, seed=seed, directed=directed)
    for source, target in graph.edges():
        if tied:
            graph[source][target]["weight"] = float(rng.randint(1, 4))
        else:
            graph[source][target]["weight"] = rng.uniform(0.1, 5.0)
    return graph


def _check_against_brute_force(graph: nx.Graph, method: str) -> None:
    for source, target, weight in graph.edges(data="weight"):
        graph[source][target]["distance"] = 1.0 / weight
    expected = _brute_force_shortest(graph, KINDS[method])
    rows = _rows(nb.score(graph, method=method, weight="weight"))
    assert len(rows) == graph.number_of_edges()
    for edge, row in rows.items():
        key = edge if edge in expected else (edge[1], edge[0])
        distance = graph.edges[key]["distance"]
        want = expected[key]
        kept = distance <= want or math.isclose(distance, want, rel_tol=1e-12)
        assert row["selected"] == (1.0 if kept else 0.0), edge
        assert row["shortest_distance"] == pytest.approx(distance if kept else want)
        assert row["distortion"] == pytest.approx(distance / want if not kept else 1.0)


def test_metric_distance_backbone_review_example() -> None:
    result = nb.score(
        _review_graph(),
        method="metric_distance_backbone",
        distance_transform="identity",
    )

    assert list(result.statistics.columns) == [
        "edge_id",
        "source_id",
        "target_id",
        "source",
        "target",
        "metric_distance_backbone_weight",
        "metric_distance_backbone_distance",
        "metric_distance_backbone_shortest_distance",
        "metric_distance_backbone_distortion",
        "metric_distance_backbone_selected",
    ]
    assert result.primary_statistic == "metric_distance_backbone_selected"
    rows = {_undirected_key(edge): row for edge, row in _rows(result).items()}
    dropped = {edge for edge, row in rows.items() if row["selected"] == 0.0}
    assert dropped == {frozenset({"B", "D"})}
    assert rows[frozenset({"B", "D"})]["shortest_distance"] == 5.0
    assert rows[frozenset({"B", "D"})]["distortion"] == pytest.approx(1.2)
    # C-E ties with C-D-E (3 + 1), so it stays.
    assert rows[frozenset({"C", "E"})]["selected"] == 1.0
    assert rows[frozenset({"C", "E"})]["distortion"] == 1.0


def test_ultrametric_distance_backbone_review_example_keeps_ties() -> None:
    result = nb.score(
        _review_graph(),
        method="ultrametric_distance_backbone",
        distance_transform="identity",
    )

    rows = {_undirected_key(edge): row for edge, row in _rows(result).items()}
    dropped = {edge for edge, row in rows.items() if row["selected"] == 0.0}
    assert dropped == {frozenset({"B", "D"}), frozenset({"C", "E"})}
    assert rows[frozenset({"B", "D"})]["distortion"] == pytest.approx(2.0)
    assert rows[frozenset({"C", "E"})]["distortion"] == pytest.approx(4.0 / 3.0)
    # A-C and B-C tie at distance 2, so both stay even though they close a cycle.
    assert rows[frozenset({"A", "C"})]["selected"] == 1.0
    assert rows[frozenset({"B", "C"})]["selected"] == 1.0


@pytest.mark.parametrize("method", METHODS)
def test_default_filter_extracts_the_backbone(method: str) -> None:
    result = (
        nb.pipeline()
        .score(method, distance_transform="identity")
        .filter("default")
        .run(_review_graph())
    )

    kept = {frozenset(edge) for edge in result.graph.edges()}
    assert frozenset({"B", "D"}) not in kept
    assert frozenset({"A", "B"}) in kept


@pytest.mark.parametrize("method", METHODS)
def test_distortion_threshold_grows_the_backbone(method: str) -> None:
    graph = _review_graph()
    sizes = []
    for value in (1.0, 1.5, 3.0):
        result = (
            nb.pipeline()
            .score(method, distance_transform="identity")
            .filter(
                "threshold",
                statistic=f"{method}_distortion",
                value=value,
                operator="less_equal",
            )
            .run(graph)
        )
        sizes.append(result.graph.number_of_edges())
    assert sizes == sorted(sizes)
    assert sizes[-1] == graph.number_of_edges()


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    "graph",
    [
        nx.karate_club_graph(),
        nx.les_miserables_graph(),
        _random_graph(1, directed=False, tied=False),
        _random_graph(2, directed=False, tied=True),
        _random_graph(3, directed=True, tied=False),
        _random_graph(4, directed=True, tied=True),
    ],
    ids=[
        "karate",
        "les_miserables",
        "random",
        "random_ties",
        "directed",
        "directed_ties",
    ],
)
def test_matches_brute_force(method: str, graph: nx.Graph) -> None:
    _check_against_brute_force(graph.copy(), method)


@pytest.mark.parametrize("seed", range(8))
def test_union_find_matches_dijkstra_for_undirected_ultrametric(seed: int) -> None:
    network = from_graph(_random_graph(seed, directed=False, tied=seed % 2 == 0))
    results = [
        compute_distance_backbone(
            network,
            kind="ultrametric",
            method_name="ultrametric_distance_backbone",
            metadata=ULTRAMETRIC_DISTANCE_BACKBONE_METADATA,
            weight="weight",
            distance_transform="inverse",
            algorithm=algorithm,
        ).statistics
        for algorithm in ("union_find", "stlp")
    ]
    assert results[0].equals(results[1])


@pytest.mark.parametrize(
    "graph",
    [nx.les_miserables_graph(), _random_graph(5, directed=True, tied=True)],
    ids=["les_miserables", "directed"],
)
def test_ultrametric_backbone_is_inside_metric_backbone(graph: nx.Graph) -> None:
    kept = {}
    for method in METHODS:
        rows = _rows(nb.score(graph, method=method, weight="weight"))
        kept[method] = {edge for edge, row in rows.items() if row["selected"] == 1.0}
    assert kept["ultrametric_distance_backbone"] <= kept["metric_distance_backbone"]


def test_metric_keeps_ties_lost_to_float_rounding() -> None:
    # 0.1 + 0.7 sums to 0.7999999999999999, a hair under the direct 0.8.
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=0.1)
    graph.add_edge("b", "c", weight=0.7)
    graph.add_edge("a", "c", weight=0.8)
    assert 0.1 + 0.7 < 0.8

    rows = _rows(
        nb.score(
            graph, method="metric_distance_backbone", distance_transform="identity"
        )
    )

    assert all(row["selected"] == 1.0 for row in rows.values())
    assert all(row["distortion"] == 1.0 for row in rows.values())


@pytest.mark.parametrize("method", METHODS)
def test_directed_edges_are_scored_per_direction(method: str) -> None:
    # The detour a -> c -> b exists only in one direction.
    graph = nx.DiGraph()
    graph.add_edge("a", "b", weight=10.0)
    graph.add_edge("b", "a", weight=10.0)
    graph.add_edge("a", "c", weight=1.0)
    graph.add_edge("c", "b", weight=1.0)

    rows = _rows(nb.score(graph, method=method, distance_transform="identity"))

    assert rows[("a", "b")]["selected"] == 0.0
    assert rows[("b", "a")]["selected"] == 1.0
    assert rows[("b", "a")]["shortest_distance"] == 10.0


@pytest.mark.parametrize("method", METHODS)
def test_inverse_transform_reads_weights_as_strength(method: str) -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1.0)
    graph.add_edge("b", "c", weight=4.0)
    graph.add_edge("a", "c", weight=4.0)

    rows = _rows(nb.score(graph, method=method))

    assert rows[("a", "b")]["distance"] == 1.0
    assert rows[("a", "b")]["selected"] == 0.0
    assert rows[("a", "b")]["shortest_distance"] == pytest.approx(
        0.5 if method == "metric_distance_backbone" else 0.25
    )


@pytest.mark.parametrize("method", METHODS)
def test_rejects_non_positive_weights(method: str) -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=0.0)

    with pytest.raises(nb.ValidationError, match="must be positive"):
        nb.score(graph, method=method)


@pytest.mark.parametrize("method", METHODS)
def test_rejects_unknown_distance_transform(method: str) -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1.0)

    with pytest.raises(nb.ConfigurationError, match="distance_transform"):
        nb.score(graph, method=method, distance_transform="log")


@pytest.mark.parametrize("method", METHODS)
def test_requires_weights(method: str) -> None:
    graph = nx.path_graph(3)

    with pytest.raises(nb.ValidationError, match="requires edge weights"):
        nb.score(graph, method=method)


@pytest.mark.parametrize("method", METHODS)
def test_handles_disconnected_graphs_and_isolated_nodes(method: str) -> None:
    graph = _review_graph()
    graph.add_edge("x", "y", weight=2.0)
    graph.add_node("lonely")

    rows = _rows(nb.score(graph, method=method, distance_transform="identity"))

    assert rows[("x", "y")]["selected"] == 1.0
    assert len(rows) == graph.number_of_edges()
