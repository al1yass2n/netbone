"""Link salience scoring method."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import networkx as nx
import pandas as pd

from netbone._tolerance import is_tie
from netbone.exceptions import ValidationError
from netbone.methods._references import reference_metadata
from netbone.methods._utils import WEIGHT_MEANING_AWARE, edge_distance, edge_weights
from netbone.network import EDGE_ID_ATTR, Network
from netbone.results import MethodResult

LINK_SALIENCE_METADATA: dict[str, object] = {
    "name": "link_salience",
    "display_name": "Link Salience",
    "target": "edge",
    "output_type": "score",
    "primary_statistic": "link_salience",
    "preferred_direction": "higher",
    "supports_directed": True,
    "directed_semantics": "outgoing_shortest_paths",
    "supports_weighted": True,
    "requires_weights": False,
    "weight_mode": "optional",
    "requires_positive_weights": True,
    "supports_multigraph": False,
    "supports_self_loops": False,
    "default_filter": "threshold",
    "default_filter_parameters": {
        "value": 0.5,
        "operator": "greater_equal",
    },
    "default_weight": "auto",
    "weight_meanings": WEIGHT_MEANING_AWARE,
    **reference_metadata("link_salience"),
}


def compute_link_salience(
    network: Network,
    *,
    weight: str | None = "weight",
) -> MethodResult:
    """Compute edge link salience from shortest-path trees rooted at each node.

    Link salience is the fraction of root nodes whose shortest-path tree or
    shortest-path directed acyclic graph contains an edge. Path lengths follow
    the network's `weight_meaning`: ``1 / weight`` for strengths and the
    weight itself for distances.

    Args:
        network: Normalized simple graph to score. Directed graphs use
            outgoing shortest paths from each root and preserve arc direction.
        weight: Edge attribute containing numeric weights. Pass `None` for
            unweighted unit-distance salience.

    Raises:
        ValidationError: If a configured weight is missing, non-numeric,
            non-finite, non-positive for strengths, or negative for distances.
    """

    weights, distances = _edge_weights_and_distances(network, weight=weight)
    salience_counts = _salience_counts(network, distances)
    node_count = network.graph.number_of_nodes()

    rows: list[dict[str, Any]] = []
    for source_id, target_id, attributes in sorted(
        network.graph.edges(data=True),
        key=lambda edge: edge[2][EDGE_ID_ATTR],
    ):
        edge_id = int(attributes[EDGE_ID_ATTR])
        count = salience_counts[edge_id]
        rows.append(
            {
                "edge_id": edge_id,
                "source_id": source_id,
                "target_id": target_id,
                "source": network.node_id_to_original[source_id],
                "target": network.node_id_to_original[target_id],
                "link_salience_weight": weights[edge_id],
                "link_salience_distance": distances[edge_id],
                "link_salience_count": count,
                "link_salience": count / node_count if node_count else 0.0,
            }
        )

    statistics = pd.DataFrame(
        rows,
        columns=[
            "edge_id",
            "source_id",
            "target_id",
            "source",
            "target",
            "link_salience_weight",
            "link_salience_distance",
            "link_salience_count",
            "link_salience",
        ],
    )
    return MethodResult(
        method_name="link_salience",
        target="edge",
        statistics=statistics,
        primary_statistic="link_salience",
        output_type="score",
        preferred_direction="higher",
        parameters={
            "weight": weight,
        },
        metadata=LINK_SALIENCE_METADATA,
        warnings=_warnings(network),
    )


def _edge_weights_and_distances(
    network: Network,
    *,
    weight: str | None,
) -> tuple[dict[int, float], dict[int, float]]:
    weights = edge_weights(network, weight=weight, method_name="link_salience")
    if weight is None:
        return weights, dict.fromkeys(weights, 1.0)
    distances: dict[int, float] = {}
    for edge_id, edge_weight in weights.items():
        source_id, target_id = network.edge_id_to_endpoints[edge_id]
        distances[edge_id] = _distance(
            edge_weight,
            weight_meaning=network.meaning_of(weight),
            source_id=source_id,
            target_id=target_id,
        )
    return weights, distances


def _distance(
    edge_weight: float,
    *,
    weight_meaning: str,
    source_id: int,
    target_id: int,
) -> float:
    if weight_meaning == "distance":
        # Zero-length links are allowed: they join nodes at the same place.
        if edge_weight < 0.0:
            raise ValidationError(
                f"Weight on edge ({source_id}, {target_id}) must be a "
                "non-negative distance for link_salience, because the "
                "network's weights are distances."
            )
        return edge_weight
    return edge_distance(
        edge_weight,
        source_id=source_id,
        target_id=target_id,
        weight_meaning=weight_meaning,
        method_name="link_salience",
    )


def _salience_counts(
    network: Network,
    distances: Mapping[int, float],
) -> dict[int, int]:
    counts = {edge_id: 0 for edge_id in network.edge_id_to_endpoints}

    for root in sorted(network.graph.nodes):
        root_distances = nx.single_source_dijkstra_path_length(
            network.graph,
            root,
            weight=lambda _source, _target, data: distances[int(data[EDGE_ID_ATTR])],
        )
        for source_id, target_id, attributes in network.graph.edges(data=True):
            edge_id = int(attributes[EDGE_ID_ATTR])
            if _is_shortest_path_edge(
                root_distances,
                source_id,
                target_id,
                distance=distances[edge_id],
                directed=network.directed,
            ):
                counts[edge_id] += 1

    return counts


def _is_shortest_path_edge(
    root_distances: Mapping[int, float],
    source_id: int,
    target_id: int,
    *,
    distance: float,
    directed: bool,
) -> bool:
    source_distance = root_distances.get(source_id)
    target_distance = root_distances.get(target_id)
    if source_distance is None or target_distance is None:
        return False
    forward = is_tie(source_distance + distance, target_distance)
    if directed:
        return forward
    return forward or is_tie(target_distance + distance, source_distance)


def _warnings(network: Network) -> tuple[str, ...]:
    if network.graph.number_of_nodes() == 0:
        return ()
    if network.directed:
        if nx.number_strongly_connected_components(network.graph) > 1:
            return (
                "Directed link salience used outgoing shortest paths and all-node "
                "normalization on a graph that is not strongly connected; "
                "unreachable roots contribute zero to an arc's salience.",
            )
        return ()
    if nx.number_connected_components(network.graph) > 1:
        return (
            "Link salience was computed on a disconnected graph; salience is "
            "normalized by all roots, so edges in smaller components cannot "
            "reach salience 1.0.",
        )
    return ()
