"""Edge betweenness centrality scoring method."""

from __future__ import annotations

from typing import Any

import pandas as pd

from netbone.methods._references import reference_metadata
from netbone.methods._utils import (
    WEIGHT_MEANING_AWARE,
    edge_betweenness_by_edge_id,
    edge_weights_and_distances,
)
from netbone.network import EDGE_ID_ATTR, Network
from netbone.results import MethodResult

EDGE_BETWEENNESS_METADATA: dict[str, object] = {
    "name": "edge_betweenness",
    "display_name": "Edge Betweenness",
    "target": "edge",
    "output_type": "score",
    "primary_statistic": "edge_betweenness",
    "preferred_direction": "higher",
    "supports_directed": False,
    "supports_weighted": True,
    "requires_weights": False,
    "weight_mode": "optional",
    "requires_positive_weights": True,
    "supports_multigraph": False,
    "supports_self_loops": False,
    "default_filter": "fraction",
    "default_filter_parameters": {
        "fraction": 0.1,
    },
    "default_weight": "auto",
    "weight_meanings": WEIGHT_MEANING_AWARE,
    "default_normalized": True,
    **reference_metadata("edge_betweenness"),
}


def compute_edge_betweenness(
    network: Network,
    *,
    weight: str | None = None,
    normalized: bool = True,
) -> MethodResult:
    """Compute edge betweenness centrality scores.

    Edge betweenness is the fraction of shortest paths between node pairs that
    pass through an edge. When `weight` is provided, path lengths follow the
    network's `weight_meaning`: ``1 / weight`` for strengths and the weight
    itself for distances.

    Args:
        network: Normalized simple undirected network to score.
        weight: Optional edge attribute. Pass `None` for unweighted shortest
            paths.
        normalized: Whether NetworkX should normalize centrality scores.

    Raises:
        ValidationError: If a configured weight is missing, non-numeric,
            non-finite, non-positive for transformed shortest-path distances,
            or boolean.
    """

    weights, distances = edge_weights_and_distances(
        network,
        weight=weight,
        method_name="edge_betweenness",
    )
    centrality = edge_betweenness_by_edge_id(
        network,
        distances=distances,
        weighted=weight is not None,
        normalized=normalized,
    )

    rows: list[dict[str, Any]] = []
    for source_id, target_id, attributes in sorted(
        network.graph.edges(data=True),
        key=lambda edge: edge[2][EDGE_ID_ATTR],
    ):
        edge_id = int(attributes[EDGE_ID_ATTR])
        rows.append(
            {
                "edge_id": edge_id,
                "source_id": source_id,
                "target_id": target_id,
                "source": network.node_id_to_original[source_id],
                "target": network.node_id_to_original[target_id],
                "edge_betweenness_weight": weights[edge_id],
                "edge_betweenness_distance": distances[edge_id],
                "edge_betweenness": centrality[edge_id],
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
            "edge_betweenness_weight",
            "edge_betweenness_distance",
            "edge_betweenness",
        ],
    )
    return MethodResult(
        method_name="edge_betweenness",
        target="edge",
        statistics=statistics,
        primary_statistic="edge_betweenness",
        output_type="score",
        preferred_direction="higher",
        parameters={
            "weight": weight,
            "normalized": normalized,
        },
        metadata=EDGE_BETWEENNESS_METADATA,
        warnings=(),
    )
