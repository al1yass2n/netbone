from __future__ import annotations

import networkx as nx
import pandas as pd
import pytest

import netbone as nb
from netbone.methods.registry import get_method, reads_weight_meaning

PATH_METHODS = [
    ("edge_betweenness", {}),
    ("node_betweenness", {}),
    ("link_salience", {}),
    ("h_backbone", {}),
    ("glanb", {"c": 1.0}),
    ("metric_distance_backbone", {}),
    ("ultrametric_distance_backbone", {}),
    ("link_prediction", {"similarity": "shortest_path"}),
    ("link_prediction", {"similarity": "preferential_attachment"}),
    ("link_prediction_iforest", {"similarities": ["shortest_path", "local_path"]}),
]


def _strength_graph() -> nx.Graph:
    graph = nx.Graph()
    for source, target, weight in [
        ("a", "b", 4.0),
        ("b", "c", 2.0),
        ("a", "c", 1.0),
        ("c", "d", 5.0),
        ("b", "d", 0.5),
        ("d", "e", 2.0),
    ]:
        graph.add_edge(source, target, weight=weight)
    return graph


def _inverted(graph: nx.Graph) -> nx.Graph:
    inverted = graph.copy()
    for _, _, attributes in inverted.edges(data=True):
        attributes["weight"] = 1.0 / attributes["weight"]
    return inverted


def test_loaders_record_the_weight_meaning(tmp_path) -> None:
    csv_path = tmp_path / "edges.csv"
    pd.DataFrame([{"source": "a", "target": "b", "weight": 2}]).to_csv(
        csv_path, index=False
    )
    graphml_path = tmp_path / "network.graphml"
    nx.write_graphml(_strength_graph(), graphml_path)

    assert nb.from_edgelist(csv_path).weight_meaning == "strength"
    assert (
        nb.from_edgelist(csv_path, weight_meaning="distance").weight_meaning
        == "distance"
    )
    assert (
        nb.from_graphml(graphml_path, weight_meaning="distance").weight_meaning
        == "distance"
    )
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")
    assert network.weight_meaning == "distance"
    assert network.summary()["weight_meaning"] == "distance"


@pytest.mark.parametrize("value", ["cost", "inverse", 1])
def test_loaders_reject_unknown_weight_meanings(tmp_path, value: object) -> None:
    csv_path = tmp_path / "edges.csv"
    pd.DataFrame([{"source": "a", "target": "b", "weight": 2}]).to_csv(
        csv_path, index=False
    )

    with pytest.raises(nb.ValidationError, match="'strength'.*'distance'"):
        nb.from_edgelist(csv_path, weight_meaning=value)  # type: ignore[arg-type]
    with pytest.raises(nb.ValidationError, match="weight_meaning"):
        nb.from_graph(_strength_graph(), weight_meaning=value)  # type: ignore[arg-type]


def test_to_undirected_keeps_the_weight_meaning() -> None:
    graph = nx.DiGraph()
    graph.add_edge("a", "b", weight=1.0)
    graph.add_edge("b", "a", weight=3.0)

    projected = nb.to_undirected(nb.from_graph(graph, weight_meaning="distance"))

    assert projected.weight_meaning == "distance"


def test_to_distance_inverts_strengths_and_marks_the_network() -> None:
    network = nb.from_graph(_strength_graph(), context="trade")

    converted = nb.to_distance(network)

    assert converted.weight_meaning == "distance"
    assert converted.metadata["distance_conversions"] == {"weight": "inverse"}
    assert converted.context == "trade"
    assert converted.node_id_to_original == network.node_id_to_original
    assert converted.edge_id_to_endpoints == network.edge_id_to_endpoints
    assert converted.to_original_graph().edges["a", "b"]["weight"] == 0.25
    # The input is left untouched.
    assert network.weight_meaning == "strength"
    assert network.to_original_graph().edges["a", "b"]["weight"] == 4.0


def test_to_distance_accepts_a_custom_conversion() -> None:
    converted = nb.to_distance(_strength_graph(), method=lambda w: 10.0 - w)

    assert converted.metadata["distance_conversions"] == {"weight": "custom"}
    assert converted.to_original_graph().edges["a", "b"]["weight"] == 6.0


def test_to_distance_rejects_bad_input() -> None:
    with pytest.raises(nb.ValidationError, match="already marked"):
        nb.to_distance(nb.from_graph(_strength_graph(), weight_meaning="distance"))
    with pytest.raises(nb.ConfigurationError, match="'inverse'"):
        nb.to_distance(_strength_graph(), method="log")

    zero = nx.Graph()
    zero.add_edge("a", "b", weight=0.0)
    with pytest.raises(nb.ValidationError, match="positive weights"):
        nb.to_distance(zero)

    unweighted = nx.path_graph(3)
    with pytest.raises(nb.ValidationError, match="finite numeric 'weight'"):
        nb.to_distance(unweighted)

    with pytest.raises(nb.ValidationError, match="positive finite"):
        nb.to_distance(_strength_graph(), method=lambda w: -w)


@pytest.mark.parametrize(("method", "parameters"), PATH_METHODS)
def test_path_methods_give_the_same_result_on_converted_distances(
    method: str, parameters: dict[str, object]
) -> None:
    strengths = nb.from_graph(_strength_graph())
    distances = nb.to_distance(strengths)

    from_strengths = nb.score(strengths, method, weight="weight", **parameters)
    from_distances = nb.score(distances, method, weight="weight", **parameters)

    primary = from_strengths.primary_statistic
    assert from_distances.statistics[primary].tolist() == pytest.approx(
        from_strengths.statistics[primary].tolist()
    )
    assert reads_weight_meaning(get_method(method))


@pytest.mark.parametrize(("method", "parameters"), PATH_METHODS)
def test_path_methods_read_distance_weights_as_path_lengths(
    method: str, parameters: dict[str, object]
) -> None:
    # Loading 1/w as distances is the same network as loading w as strengths.
    from_strengths = nb.score(_strength_graph(), method, weight="weight", **parameters)
    from_distances = nb.score(
        nb.from_graph(_inverted(_strength_graph()), weight_meaning="distance"),
        method,
        weight="weight",
        **parameters,
    )

    primary = from_strengths.primary_statistic
    assert from_distances.statistics[primary].tolist() == pytest.approx(
        from_strengths.statistics[primary].tolist()
    )


def test_glanb_follows_the_weight_meaning() -> None:
    graph = _strength_graph()

    strengths = nb.score(graph, "glanb", weight="weight", c=1.0)
    distances = nb.score(
        nb.from_graph(graph, weight_meaning="distance"), "glanb", weight="weight", c=1.0
    )

    assert strengths.statistics["glanb_distance"].tolist() == pytest.approx(
        [1.0 / w for w in strengths.statistics["glanb_weight"]]
    )
    assert (
        distances.statistics["glanb_distance"].tolist()
        == distances.statistics["glanb_weight"].tolist()
    )


def test_strength_methods_refuse_distance_networks() -> None:
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")

    with pytest.raises(nb.ValidationError, match="reads edge weights as strengths"):
        nb.score(network, "disparity")
    with pytest.raises(nb.ValidationError, match="allow_distance=True"):
        nb.pipeline().score("noise_corrected").filter("default").run(network)


def test_allow_distance_runs_strength_methods_with_a_warning() -> None:
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")
    strengths = nb.from_graph(_strength_graph())

    result = nb.score(network, "disparity", allow_distance=True)
    reference = nb.score(strengths, "disparity")

    assert result.statistics[result.primary_statistic].tolist() == pytest.approx(
        reference.statistics[reference.primary_statistic].tolist()
    )
    assert result.parameters["allow_distance"] is True
    assert any("allow_distance=True" in warning for warning in result.warnings)


def test_allow_distance_survives_a_pipeline_round_trip() -> None:
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")
    method_result = nb.score(network, "disparity", allow_distance=True)
    backbone = nb.filter_scores(network, method_result, "significance", alpha=0.5)

    restored = nb.Pipeline.from_dict(backbone.pipeline_config)

    assert restored.run(network).selection.selected_ids == (
        backbone.selection.selected_ids
    )


def test_allow_distance_warns_where_it_has_no_effect() -> None:
    distances = nb.from_graph(_strength_graph(), weight_meaning="distance")
    no_effect = [
        nb.score(_strength_graph(), "disparity", allow_distance=True),
        nb.score(distances, "edge_betweenness", allow_distance=True),
        nb.score(distances, "edge_weight", weight=None, allow_distance=True),
        nb.score(distances, "gspar", allow_distance=True),
    ]
    used = nb.score(distances, "disparity", allow_distance=True)

    for result in no_effect:
        assert "allow_distance" not in result.parameters
        assert any("did not need allow_distance" in w for w in result.warnings)
    assert not any("did not need" in warning for warning in used.warnings)
    assert "allow_distance" not in nb.score(distances, "edge_betweenness").warnings


def test_allow_distance_must_be_boolean() -> None:
    with pytest.raises(nb.ConfigurationError, match="allow_distance"):
        nb.score(_strength_graph(), "disparity", allow_distance="yes")


def test_methods_that_ignore_weights_run_on_distance_networks() -> None:
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")

    result = nb.score(network, "gspar")

    assert not result.statistics.empty


def test_removed_distance_transform_points_to_the_new_way() -> None:
    with pytest.raises(nb.ConfigurationError, match="weight_meaning='distance'"):
        nb.score(_strength_graph(), "edge_betweenness", distance_transform="identity")
    with pytest.raises(nb.ConfigurationError, match="to_distance"):
        nb.pipeline().score("link_salience", distance_transform="inverse")
    with pytest.raises(nb.ConfigurationError, match="removed in netbone 0.4.0"):
        nb.Pipeline.from_dict(
            {
                "method": {
                    "name": "h_backbone",
                    "parameters": {"distance_transform": "identity"},
                }
            }
        )


def _metric_distances() -> nb.Network:
    graph = nx.les_miserables_graph()
    return nb.from_graph(_inverted(graph), weight_meaning="distance")


def test_backbone_graphs_keep_the_weight_meaning() -> None:
    backbone = (
        nb.pipeline()
        .score("metric_distance_backbone")
        .filter("default")
        .run(_metric_distances())
    )

    assert backbone.graph.graph["netbone_weight_meaning"] == "distance"
    # The metric backbone of a metric backbone is itself.
    again = nb.score(backbone.graph, "metric_distance_backbone")
    assert again.parameters["weight_meaning"] == "distance"
    assert again.statistics["metric_distance_backbone_selected"].sum() == (
        backbone.graph.number_of_edges()
    )


def test_graphml_files_keep_the_weight_meaning(tmp_path) -> None:
    path = tmp_path / "backbone.graphml"
    network = nb.to_distance(nb.from_graph(_strength_graph()))
    nx.write_graphml(network.to_original_graph(), path)

    loaded = nb.from_graphml(path)
    assert loaded.weight_meaning == "distance"
    assert nb.from_graphml(path, weight_meaning="strength").weight_meaning == (
        "strength"
    )


def test_an_explicit_meaning_wins_over_the_stored_one() -> None:
    exported = nb.from_graph(_strength_graph(), weight_meaning="distance")
    graph = exported.to_original_graph()

    assert nb.from_graph(graph).weight_meaning == "distance"
    assert nb.from_graph(graph, weight_meaning="strength").weight_meaning == (
        "strength"
    )


def test_results_record_how_the_weights_were_read() -> None:
    strengths = nb.score(_strength_graph(), "link_salience")
    distances = nb.score(_metric_distances(), "link_salience")
    unweighted = nb.score(_strength_graph(), "link_salience", weight=None)
    ignored = nb.score(_strength_graph(), "gspar")

    assert strengths.parameters["weight_meaning"] == "strength"
    assert distances.parameters["weight_meaning"] == "distance"
    assert "weight_meaning" not in unweighted.parameters
    assert "weight_meaning" not in ignored.parameters


def test_replayed_settings_check_the_weight_meaning() -> None:
    backbone = (
        nb.pipeline()
        .score("edge_betweenness")
        .filter("default")
        .run(_metric_distances())
    )
    config = backbone.pipeline_config
    assert config["method"]["parameters"]["weight_meaning"] == "distance"

    replay = nb.Pipeline.from_dict(config)
    assert replay.run(_metric_distances()).selection.selected_ids == (
        backbone.selection.selected_ids
    )
    strengths = nb.from_graph(_inverted(nx.les_miserables_graph()))
    with pytest.raises(nb.ValidationError, match="weight_meaning='distance'"):
        replay.run(strengths)
    with pytest.raises(nb.ConfigurationError, match="'strength' or 'distance'"):
        nb.score(strengths, "edge_betweenness", weight_meaning="cost")


def test_to_distance_marks_only_the_converted_attribute() -> None:
    graph = _strength_graph()
    for _, _, attributes in graph.edges(data=True):
        attributes["flow"] = attributes["weight"] * 2

    converted = nb.to_distance(graph, weight="flow")

    assert converted.meaning_of("flow") == "distance"
    assert converted.meaning_of("weight") == "strength"
    assert converted.weight_meaning == "strength"
    assert converted.metadata["distance_conversions"] == {"flow": "inverse"}
    assert converted.to_original_graph().edges["a", "b"]["flow"] == 0.125
    assert converted.to_original_graph().edges["a", "b"]["weight"] == 4.0
    # Path methods read each attribute with its own meaning.
    flow = nb.score(converted, "edge_betweenness", weight="flow")
    weight = nb.score(converted, "edge_betweenness", weight="weight")
    assert flow.statistics["edge_betweenness"].tolist() == pytest.approx(
        weight.statistics["edge_betweenness"].tolist()
    )
    # Strength methods refuse only the converted attribute.
    nb.score(converted, "disparity", weight="weight")
    with pytest.raises(nb.ValidationError, match="'flow' weights"):
        nb.score(converted, "disparity", weight="flow")
    with pytest.raises(nb.ValidationError, match="already marked"):
        nb.to_distance(converted, weight="flow")
    # The per-attribute meaning survives an export.
    reloaded = nb.from_graph(converted.to_original_graph())
    assert reloaded.meaning_of("flow") == "distance"
    assert reloaded.meaning_of("weight") == "strength"


def test_refusal_suggests_only_fixes_the_method_accepts() -> None:
    network = nb.from_graph(_strength_graph(), weight_meaning="distance")

    with pytest.raises(nb.ValidationError) as required:
        nb.score(network, "disparity")
    assert "allow_distance=True" in str(required.value)
    assert "weight=None" not in str(required.value)

    with pytest.raises(nb.ValidationError) as optional:
        nb.score(network, "edge_weight")
    assert "weight=None" in str(optional.value)
    nb.score(network, "edge_weight", weight=None)


def test_tie_strength_warning_only_when_the_meaning_was_not_chosen(tmp_path) -> None:
    def warned(network: object) -> bool:
        result = nb.score(network, "link_salience")
        return any("tie strength" in warning for warning in result.warnings)

    csv_path = tmp_path / "edges.csv"
    pd.DataFrame([{"source": "a", "target": "b", "weight": 2}]).to_csv(
        csv_path, index=False
    )
    chosen = nb.from_graph(_strength_graph(), weight_meaning="strength")

    assert warned(_strength_graph())
    assert warned(nb.from_edgelist(csv_path))
    assert not warned(chosen)
    assert not warned(nb.from_edgelist(csv_path, weight_meaning="strength"))
    # The choice travels with exported graphs and GraphML files.
    assert not warned(chosen.to_original_graph())
    graphml_path = tmp_path / "chosen.graphml"
    nx.write_graphml(chosen.to_original_graph(), graphml_path)
    assert not warned(nb.from_graphml(graphml_path))


def test_reciprocal_merge_choice_works_for_distances() -> None:
    graph = nx.DiGraph()
    graph.add_edge("a", "b", weight=0.5)
    graph.add_edge("b", "a", weight=0.125)
    network = nb.from_graph(graph, weight_meaning="distance")

    merged = {
        rule: nb.to_undirected(network, reciprocal_merge=rule)
        for rule in ("sum", "mean", "max", "min")
    }

    assert {
        rule: projected.to_original_graph()["a"]["b"]["weight"]
        for rule, projected in merged.items()
    } == {"sum": 0.625, "mean": 0.3125, "max": 0.5, "min": 0.125}
    assert all(p.weight_meaning == "distance" for p in merged.values())
    assert nb.to_undirected(network).to_original_graph()["a"]["b"]["weight"] == 0.625
