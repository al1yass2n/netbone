"""Tie tolerance: computed values that are equal on paper must compare equal."""

from __future__ import annotations

from fractions import Fraction

import networkx as nx
import pandas as pd
import pytest

import netbone as nb
from netbone._tolerance import TIE_TOLERANCE, at_least, exceeds, is_tie, tie_mask
from netbone.filters.fraction import apply_fraction
from netbone.results import MethodResult


def _tied_square() -> nx.Graph:
    # With inverse weights, a-b-d costs 1/2 + 1/12 and a-c-d costs 1/3 + 1/4.
    # Both are 7/12, but floating point gives 0.58333333333333337 and
    # 0.58333333333333326, so an exact comparison keeps only one path.
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=2.0)
    graph.add_edge("b", "d", weight=12.0)
    graph.add_edge("a", "c", weight=3.0)
    graph.add_edge("c", "d", weight=4.0)
    return graph


def _exact_distance_graph(graph: nx.Graph) -> nx.Graph:
    exact = nx.Graph()
    exact.add_nodes_from(graph.nodes)
    for source, target, weight in graph.edges(data="weight"):
        exact.add_edge(source, target, distance=1 / Fraction(weight))
    return exact


def _exact_edge_betweenness(graph: nx.Graph) -> dict[frozenset[object], float]:
    values = nx.edge_betweenness_centrality(
        _exact_distance_graph(graph), normalized=True, weight="distance"
    )
    return {frozenset(edge): float(value) for edge, value in values.items()}


def _exact_node_betweenness(graph: nx.Graph) -> dict[object, float]:
    values = nx.betweenness_centrality(
        _exact_distance_graph(graph), normalized=True, weight="distance"
    )
    return {node: float(value) for node, value in values.items()}


def _edge_values(
    result: nb.MethodResult, column: str
) -> dict[frozenset[object], float]:
    return {
        frozenset((row["source"], row["target"])): row[column]
        for row in result.statistics.to_dict(orient="records")
    }


def _scaled(graph: nx.Graph, factor: float) -> nx.Graph:
    scaled = graph.copy()
    for source, target, weight in graph.edges(data="weight"):
        scaled[source][target]["weight"] = weight * factor
    return scaled


def test_is_tie_is_relative() -> None:
    assert is_tie(1 / 2 + 1 / 12, 1 / 3 + 1 / 4)
    assert is_tie(1e12, 1e12 * (1 + TIE_TOLERANCE / 2))
    assert not is_tie(1e-12, 2e-12)
    assert not is_tie(1.0, 1.0 + 1e-6)
    assert is_tie(1e-10, 0.0, scale=1.0)
    assert not is_tie(1e-10, 0.0)


def test_exceeds_and_at_least_ignore_rounding() -> None:
    assert not exceeds(1.0 + 1e-15, 1.0)
    assert exceeds(1.1, 1.0)
    assert at_least(1.0 - 1e-15, 1.0)
    assert not at_least(0.9, 1.0)


def test_tie_mask_matches_values_within_tolerance() -> None:
    values = pd.Series([0.3, 0.1 + 0.2, 0.31, 0.0])

    assert tie_mask(values, 0.3).tolist() == [True, True, False, False]


def test_edge_betweenness_counts_paths_that_tie_up_to_rounding() -> None:
    graph = _tied_square()

    result = nb.score(graph, method="edge_betweenness", weight="weight")

    assert _edge_values(result, "edge_betweenness") == pytest.approx(
        _exact_edge_betweenness(graph), rel=1e-12
    )


def test_node_betweenness_counts_paths_that_tie_up_to_rounding() -> None:
    graph = _tied_square()

    result = nb.score(graph, method="node_betweenness", weight="weight")
    values = {
        row["node"]: row["node_betweenness"]
        for row in result.statistics.to_dict(orient="records")
    }

    assert values == pytest.approx(_exact_node_betweenness(graph), rel=1e-12)


def test_h_backbone_bridges_count_paths_that_tie_up_to_rounding() -> None:
    graph = _tied_square()

    result = nb.score(graph, method="h_backbone", weight="weight")
    bridges = _edge_values(result, "h_backbone_bridge")

    exact = nx.edge_betweenness_centrality(
        _exact_distance_graph(graph), normalized=False, weight="distance"
    )
    node_count = graph.number_of_nodes()
    expected = {
        frozenset(edge): float(value) / node_count for edge, value in exact.items()
    }

    assert bridges == pytest.approx(expected, rel=1e-12)


def test_betweenness_matches_exact_arithmetic_on_karate_club() -> None:
    graph = nx.karate_club_graph()

    edges = nb.score(graph, method="edge_betweenness", weight="weight")
    nodes = nb.score(graph, method="node_betweenness", weight="weight")
    node_values = {
        row["node"]: row["node_betweenness"]
        for row in nodes.statistics.to_dict(orient="records")
    }

    assert _edge_values(edges, "edge_betweenness") == pytest.approx(
        _exact_edge_betweenness(graph), rel=1e-9, abs=1e-15
    )
    assert node_values == pytest.approx(
        _exact_node_betweenness(graph), rel=1e-9, abs=1e-15
    )


@pytest.mark.parametrize(
    ("method", "parameters"),
    [
        ("edge_betweenness", {}),
        ("node_betweenness", {}),
        ("link_salience", {}),
        ("glanb", {"c": 1.0}),
        ("metric_distance_backbone", {}),
        ("ultrametric_distance_backbone", {}),
    ],
)
@pytest.mark.parametrize("factor", [1e-12, 1e12])
def test_path_methods_do_not_depend_on_weight_scale(
    method: str, parameters: dict[str, object], factor: float
) -> None:
    graph = nx.karate_club_graph()
    graph.add_edge(0, 33, weight=1.0)

    base = nb.score(graph, method=method, weight="weight", **parameters)
    scaled = nb.score(
        _scaled(graph, factor), method=method, weight="weight", **parameters
    )
    column = base.primary_statistic

    assert scaled.statistics[column].tolist() == pytest.approx(
        base.statistics[column].tolist(), rel=1e-9, abs=1e-15
    )


def test_link_salience_ignores_short_detours_at_large_weights() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1e13)
    graph.add_edge("b", "c", weight=1e13)
    graph.add_edge("a", "c", weight=1e12)

    result = nb.score(graph, method="link_salience", weight="weight")

    assert _edge_values(result, "link_salience")[frozenset(("a", "c"))] == 0.0


def _near_tie_result() -> MethodResult:
    return MethodResult(
        method_name="edge_weight",
        target="edge",
        statistics=pd.DataFrame(
            {
                "edge_id": [0, 1, 2, 3],
                "source_id": [0, 1, 2, 3],
                "target_id": [1, 2, 3, 4],
                "source": ["a", "b", "c", "d"],
                "target": ["b", "c", "d", "e"],
                # 0.1 + 0.2 and 0.3 are equal on paper but not in floating point.
                "score": [1.0, 0.1 + 0.2, 0.3, 0.0],
            }
        ),
        primary_statistic="score",
        output_type="score",
        preferred_direction="higher",
        parameters={},
        metadata={},
    )


def test_fraction_include_all_ties_keeps_ties_up_to_rounding() -> None:
    selection = apply_fraction(_near_tie_result(), fraction=0.5)

    assert selection.selected_ids == (0, 1, 2)
    assert selection.parameters["affected_tied_ids"] == [1, 2]


def test_fraction_raise_on_tie_detects_ties_up_to_rounding() -> None:
    with pytest.raises(nb.ConfigurationError):
        apply_fraction(_near_tie_result(), fraction=0.5, tie_policy="raise_on_tie")


def test_fraction_random_seeded_draws_from_ties_up_to_rounding() -> None:
    selection = apply_fraction(
        _near_tie_result(), fraction=0.5, tie_policy="random_seeded", random_seed=1
    )

    assert len(selection.selected_ids) == 2
    assert 0 in selection.selected_ids
