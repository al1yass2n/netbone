"""Modularity backbone scores nodes by modularity vitality."""

from __future__ import annotations

import networkx as nx
import pytest

import netbone as nb
from netbone.exceptions import ConfigurationError, ValidationError


def _brute_force_vitality(
    graph: nx.Graph, communities: dict[int, set[object]], weight: str | None
) -> dict[object, float]:
    full = nx.community.modularity(graph, communities.values(), weight=weight)
    vitalities = {}
    for node in graph:
        reduced = graph.copy()
        reduced.remove_node(node)
        parts = [members - {node} for members in communities.values()]
        parts = [members for members in parts if members]
        without = (
            nx.community.modularity(reduced, parts, weight=weight)
            if reduced.number_of_edges()
            else 0.0
        )
        vitalities[node] = full - without
    return vitalities


def _communities(statistics) -> dict[int, set[object]]:
    communities: dict[int, set[object]] = {}
    for node, community in zip(
        statistics["node"], statistics["modularity_backbone_community"], strict=True
    ):
        communities.setdefault(int(community), set()).add(node)
    return communities


@pytest.mark.parametrize("weighted", [True, False])
def test_vitality_matches_recomputed_modularity(weighted: bool) -> None:
    graph = nx.les_miserables_graph()
    weight = "weight" if weighted else None

    result = nb.score(graph, method="modularity_backbone", weight=weight)
    statistics = result.statistics
    expected = _brute_force_vitality(graph, _communities(statistics), weight)

    assert result.target == "node"
    assert result.primary_statistic == "modularity_backbone_score"
    for node, vitality, score in zip(
        statistics["node"],
        statistics["modularity_backbone_vitality"],
        statistics["modularity_backbone_score"],
        strict=True,
    ):
        assert vitality == pytest.approx(expected[node], abs=1e-12)
        assert score == pytest.approx(abs(expected[node]), abs=1e-12)
    assert result.metadata["modularity"] == pytest.approx(
        nx.community.modularity(graph, _communities(statistics).values(), weight=weight)
    )


def test_bridge_between_communities_has_negative_vitality() -> None:
    graph = nx.barbell_graph(5, 1)

    statistics = nb.score(graph, method="modularity_backbone").statistics
    vitality = dict(
        zip(statistics["node"], statistics["modularity_backbone_vitality"], strict=True)
    )

    assert statistics["modularity_backbone_community"].nunique() == 2
    assert vitality[5] == min(vitality.values()) < 0.0
    assert all(vitality[node] > 0.0 for node in range(4))


def test_signed_vitality_separates_cores_from_linking_nodes() -> None:
    graph = nx.barbell_graph(5, 1)

    absolute = nb.score(graph, method="modularity_backbone").statistics
    signed = nb.score(graph, method="modularity_backbone", vitality="signed")

    assert signed.parameters["vitality"] == "signed"
    scores = signed.statistics["modularity_backbone_score"]
    assert scores.tolist() == signed.statistics["modularity_backbone_vitality"].tolist()
    assert absolute["modularity_backbone_score"].tolist() == scores.abs().tolist()
    linking = (
        nb.pipeline()
        .score("modularity_backbone", vitality="signed")
        .filter("threshold", value=0, operator="less")
        .run(graph)
    )
    assert 5 in linking.graph
    assert 0 not in linking.graph


def test_random_state_makes_runs_repeatable() -> None:
    graph = nx.les_miserables_graph()

    first = nb.score(graph, method="modularity_backbone", random_state=3)
    second = nb.score(graph, method="modularity_backbone", random_state=3)

    assert first.statistics.equals(second.statistics)
    assert first.parameters == {
        "weight": "weight",
        "random_state": 3,
        "vitality": "absolute",
        "weight_meaning": "strength",
    }


def test_default_filter_keeps_top_fraction_of_nodes() -> None:
    graph = nx.karate_club_graph()

    result = nb.pipeline().score("modularity_backbone").filter("default").run(graph)

    assert result.selection.parameters["statistic"] == "modularity_backbone_score"
    assert result.graph.number_of_nodes() == 4


def test_graph_without_edges_scores_zero() -> None:
    graph = nx.empty_graph(3)

    statistics = nb.score(graph, method="modularity_backbone").statistics

    assert statistics["modularity_backbone_score"].tolist() == [0.0, 0.0, 0.0]


def test_rejects_bad_weights_and_parameters() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=0)
    graph.add_edge("b", "c", weight=1)

    with pytest.raises(ValidationError, match="positive"):
        nb.score(graph, method="modularity_backbone")
    with pytest.raises(ConfigurationError, match="random_state"):
        nb.score(graph, method="modularity_backbone", weight=None, random_state=1.5)
    with pytest.raises(ConfigurationError, match="vitality"):
        nb.score(graph, method="modularity_backbone", weight=None, vitality="raw")
    with pytest.raises(ConfigurationError, match="does not accept"):
        nb.score(graph, method="modularity_backbone", resolution=2)
