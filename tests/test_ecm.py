"""Enhanced configuration model p-values for weighted edges."""

from __future__ import annotations

import networkx as nx
import pytest

import netbone as nb
from netbone.exceptions import ConfigurationError, ValidationError


def test_single_edge_pvalue_matches_closed_form() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=3)

    result = nb.score(graph, method="ecm")

    # The pair is surely linked and its mean weight must be 3, so y_a y_b = 2/3.
    assert result.statistics["ecm_probability"].tolist() == pytest.approx([1.0])
    assert result.statistics["ecm_pvalue"].tolist() == pytest.approx([(2 / 3) ** 2])
    assert result.metadata["converged"] is True


def test_fitted_model_keeps_degrees_and_strengths() -> None:
    graph = nx.les_miserables_graph()

    result = nb.score(graph, method="ecm")
    statistics = result.statistics

    assert result.output_type == "pvalue"
    assert result.primary_statistic == "ecm_pvalue"
    assert result.metadata["converged"] is True
    assert result.metadata["relative_error"] <= 1e-8
    assert result.warnings == ()
    assert ((statistics["ecm_pvalue"] > 0) & (statistics["ecm_pvalue"] <= 1)).all()
    assert statistics["ecm_weight"].tolist() == [
        int(graph.edges[source, target]["weight"])
        for source, target in zip(
            statistics["source"], statistics["target"], strict=True
        )
    ]


def test_triangle_pvalues_match_hand_calculation() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1)
    graph.add_edge("b", "c", weight=2)
    graph.add_edge("a", "c", weight=3)

    statistics = nb.score(graph, method="ecm").statistics
    pvalues = {
        (source, target): pvalue
        for source, target, pvalue in zip(
            statistics["source"],
            statistics["target"],
            statistics["ecm_pvalue"],
            strict=True,
        )
    }

    # Every pair is surely linked, so each p-value is (y_i y_j)^(w - 1), with
    # y_i y_j = 1 - 1 / w fixed by each pair's mean weight.
    assert pvalues == pytest.approx(
        {("a", "b"): 1.0, ("b", "c"): 1 / 2, ("a", "c"): 4 / 9}
    )


def test_star_pvalues_match_closed_form() -> None:
    graph = nx.star_graph(5)
    nx.set_edge_attributes(graph, 2, "weight")

    statistics = nb.score(graph, method="ecm").statistics

    # Every leaf has one link to the hub and a mean weight of 2, so y_i y_j = 1/2.
    assert statistics["ecm_probability"].tolist() == pytest.approx([1.0] * 5)
    assert statistics["ecm_pvalue"].tolist() == pytest.approx([0.5] * 5)


def test_default_filter_resolves_to_significance() -> None:
    graph = nx.les_miserables_graph()

    result = nb.pipeline().score("ecm").filter("default").run(graph)

    assert result.selection.statistic == "ecm_pvalue"
    assert 0 < result.graph.number_of_edges() < graph.number_of_edges()


def test_warns_when_fit_stops_early() -> None:
    graph = nx.les_miserables_graph()

    result = nb.score(graph, method="ecm", max_iterations=1)

    assert result.metadata["converged"] is False
    assert "stopped after 1 iterations" in result.warnings[0]


def test_isolated_nodes_are_ignored() -> None:
    graph = nx.Graph()
    graph.add_node("z")
    graph.add_edge("a", "b", weight=2)
    graph.add_edge("b", "c", weight=4)

    result = nb.score(graph, method="ecm")

    assert len(result.statistics) == 2
    assert result.metadata["converged"] is True


def test_requires_positive_integer_counts() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1.5)
    with pytest.raises(ValidationError, match="integer count"):
        nb.score(graph, method="ecm")

    graph.edges["a", "b"]["weight"] = 0
    with pytest.raises(ValidationError, match="positive"):
        nb.score(graph, method="ecm")

    unweighted = nx.path_graph(3)
    with pytest.raises(ValidationError, match="requires edge weights"):
        nb.score(unweighted, method="ecm")


def test_rejects_bad_parameters() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=2)

    with pytest.raises(ConfigurationError, match="tolerance"):
        nb.score(graph, method="ecm", tolerance=0)
    with pytest.raises(ConfigurationError, match="max_iterations"):
        nb.score(graph, method="ecm", max_iterations=0)
    with pytest.raises(ConfigurationError, match="max_iterations"):
        nb.score(graph, method="ecm", max_iterations=2.0)
