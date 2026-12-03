from __future__ import annotations

import json

import networkx as nx
import pytest

import netbone as nb
from netbone.exceptions import ConfigurationError

WORDS = {"nodes": "characters", "edges": "co-appearances", "weight": "shared chapters"}

# Parameters each method needs on Les Misérables, plus the filter to apply.
RUNS = {
    "glanb": ({"c": 1.0}, "default", {}),
    "link_prediction": (
        {"similarity": "local_path"},
        "fraction",
        {"fraction": 0.1, "direction": "lower"},
    ),
    "link_prediction_iforest": (
        {"similarities": ["preferential_attachment"]},
        "default",
        {},
    ),
    "edge_weight": ({}, "threshold", {"value": 4, "operator": "greater_equal"}),
}


@pytest.fixture(scope="module")
def les_miserables() -> nx.Graph:
    return nx.les_miserables_graph()


def _run(graph: nx.Graph, name: str, *, filter_name: str = "default", **kwargs):
    method_parameters, default_filter, filter_parameters = RUNS.get(
        name, ({}, filter_name, {})
    )
    return (
        nb.pipeline()
        .score(name, **{**method_parameters, **kwargs})
        .filter(default_filter, **filter_parameters)
        .run(graph)
    )


def test_disparity_description_reads_in_the_readers_words(les_miserables) -> None:
    result = (
        nb.pipeline()
        .score("disparity")
        .filter("significance", alpha=0.05)
        .run(les_miserables)
    )

    description = result.describe(**WORDS)

    assert description.lines == (
        ("Kept", "26 of 254 co-appearances (10%), Disparity at p < 0.05."),
        (
            "Edges",
            "Kept co-appearances carry an unusually large share of the shared "
            "chapters of at least one of their two characters.",
        ),
        (
            "Nodes",
            "31 of 77 characters keep at least one of their co-appearances. "
            "The other 46 have no co-appearances that stand out, usually because "
            "they split their shared chapters evenly.",
        ),
        (
            "Groups",
            "The kept co-appearances form 6 groups of 14, 9, 2, 2, 2 and 2 "
            "characters. The largest centers on Valjean, the next on Myriel.",
        ),
        (
            "Note",
            "17 of the 26 kept co-appearances join characters that have no other "
            "co-appearances. The leaf policy keeps them without a test.",
        ),
        ("Note", "No correction was used. With Holm, 17 co-appearances remain."),
    )
    assert description.compact[:3] == (
        (
            "Edges",
            "Kept co-appearances carry an unusually large share of the shared "
            "chapters of at least one of their two characters.",
        ),
        (
            "Nodes",
            "Kept characters have at least one of these co-appearances, small "
            "ones included. The other 46 have no co-appearances that stand out, "
            "usually because they split their shared chapters evenly.",
        ),
        (
            "Groups",
            "14, 9, 2, 2, 2 and 2 characters. The largest centers on Valjean, the "
            "next on Myriel.",
        ),
    )
    assert description.compact[3:] == description.lines[4:]
    assert description.note_kinds == ("leaf", "correction")
    assert description.component_sizes == (14, 9, 2, 2, 2, 2)
    assert str(description).startswith("Kept: 26 of 254 co-appearances (10%)")
    assert description.to_markdown().startswith("- **Kept:** 26 of 254")
    assert json.loads(json.dumps(description.to_dict()))["words"] == WORDS


def test_option_changes_the_edges_line_and_the_notes(les_miserables) -> None:
    result = (
        nb.pipeline()
        .score("disparity", pvalue_aggregation="max", leaf_policy="ignore")
        .filter("significance", alpha=0.05)
        .run(les_miserables)
    )

    description = result.describe(**WORDS)

    assert description.text("Edges") == (
        "Kept co-appearances carry an unusually large share of the shared "
        "chapters of both of their characters."
    )
    assert description.notes[0].startswith(
        "17 co-appearances end at characters that have no other co-appearances. "
        "With the leaf policy set to ignore, the other end decides alone"
    )


def test_node_methods_describe_the_kept_nodes(les_miserables) -> None:
    result = _run(les_miserables, "node_betweenness")

    assert result.describe(**WORDS).lines == (
        (
            "Kept",
            "8 of 77 characters (10%), Node Betweenness keeping the top 10% by "
            "betweenness.",
        ),
        (
            "Nodes",
            "Kept characters are the brokers: many shortest routes between other "
            "characters pass through them.",
        ),
        (
            "Edges",
            "The backbone keeps all 13 original co-appearances among the kept "
            "characters.",
        ),
        ("Groups", "The kept characters form one group, centered on Valjean."),
    )


def test_selection_methods_and_their_notes(les_miserables) -> None:
    h_backbone = _run(les_miserables, "h_backbone").describe(**WORDS)
    primary = _run(les_miserables, "primary_linkage").describe(**WORDS)

    assert h_backbone.text("Kept") == (
        "14 of 254 co-appearances (5.5%), h-Backbone using its own selection."
    )
    assert h_backbone.notes == (
        "11 kept co-appearances pass as strong (shared chapters at least 11) and "
        "5 as bridges; 2 pass both.",
    )
    assert primary.text("Groups").endswith(
        "Each group is a tree that hangs from one pair of characters that pick "
        "each other."
    )


def test_ranking_end_and_ties_appear_in_the_description(les_miserables) -> None:
    low = _run(les_miserables, "link_prediction").describe(**WORDS)
    betweenness = _run(les_miserables, "edge_betweenness").describe(**WORDS)

    assert low.text("Kept").endswith("keeping the lowest 10% by similarity.")
    assert low.text("Edges").startswith(
        "Kept co-appearances are poorly predicted by the rest of the network"
    )
    assert "nothing else in the network predicts them" in low.notes[0]
    assert betweenness.notes == (
        "Ties at the cutoff kept 40 co-appearances instead of the 26 asked for.",
    )


@pytest.mark.parametrize("name", nb.list_methods())
def test_every_method_describes_its_backbone(les_miserables, name: str) -> None:
    description = _run(les_miserables, name).describe(**WORDS)
    labels = [label for label, _ in description.lines]

    assert labels[0] == "Kept"
    assert set(labels[1:3]) == {"Edges", "Nodes"}
    assert labels.count("Note") <= 2
    for _, text in description.lines:
        assert text.endswith(".")
        assert "{" not in text and "}" not in text


def test_default_words_and_word_validation(les_miserables) -> None:
    result = _run(les_miserables, "maximum_spanning_forest")

    assert result.describe().text("Kept") == (
        "76 of 254 edges (30%), Maximum Spanning Forest using its own selection."
    )
    assert result.describe(nodes="  ").words["nodes"] == "nodes"
    with pytest.raises(ConfigurationError):
        result.describe(nodes=3)  # type: ignore[arg-type]


def test_a_weight_named_as_a_count_reads_as_its_plural(les_miserables) -> None:
    result = _run(les_miserables, "edge_weight")

    description = result.describe(weight="The number of  shared chapters")
    assert description.words["weight"] == "shared chapters"
    assert description.text("Edges") == "Kept edges have the most shared chapters."
    assert result.describe(weight="number of").words["weight"] == "number of"


def test_empty_backbone_has_no_groups_line() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1.0)
    graph.add_edge("b", "c", weight=2.0)
    result = (
        nb.pipeline()
        .score("edge_weight")
        .filter("threshold", value=5, operator="greater")
        .run(graph)
    )

    description = result.describe()

    assert description.text("Kept") == "0 of 2 edges (0%), Edge Weight with weight > 5."
    assert description.text("Nodes") == "None of the 3 nodes keep any of their edges."
    assert description.text("Groups") is None


def test_directed_networks_use_weak_groups() -> None:
    graph = nx.DiGraph()
    graph.add_weighted_edges_from([("a", "b", 3), ("b", "c", 1), ("d", "e", 2)])
    result = (
        nb.pipeline()
        .score("edge_weight")
        .filter("threshold", value=0, operator="greater")
        .run(graph)
    )

    assert result.summary()["component_sizes"] == [3, 2]
    assert result.describe(edges="payments").text("Groups") == (
        "The kept payments form 2 groups of 3 and 2 nodes. The largest centers on b."
    )


def test_report_and_bundle_carry_the_description(les_miserables, tmp_path) -> None:
    result = _run(les_miserables, "disparity")

    payload = nb.report(result, **WORDS).to_dict()
    bundle = nb.save_experiment(result, tmp_path / "bundle", **WORDS)
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))

    assert payload["sections"]["description"][0] == (
        "Kept: 26 of 254 co-appearances (10%), Disparity at p < 0.05."
    )
    assert manifest["files"]["description_markdown"] == "description.md"
    assert (
        (bundle / "description.md")
        .read_text(encoding="utf-8")
        .startswith(
            "# What this backbone means\n\n- **Kept:** 26 of 254 co-appearances"
        )
    )
