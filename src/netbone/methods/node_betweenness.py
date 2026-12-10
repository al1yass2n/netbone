"""Node betweenness centrality scoring method."""

from __future__ import annotations

from typing import Any

import pandas as pd

from netbone.methods._references import reference_metadata
from netbone.methods._utils import (
    WEIGHT_MEANING_AWARE,
    edge_weights_and_distances,
    node_betweenness_by_node_id,
)
from netbone.network import Network
from netbone.results import MethodResult

NODE_BETWEENNESS_METADATA: dict[str, object] = {
    "name": "node_betweenness",
    "display_name": "Node Betweenness",
    "target": "node",
    "output_type": "score",
    "primary_statistic": "node_betweenness",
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
    "default_endpoints": False,
    **reference_metadata("node_betweenness"),
}


def compute_node_betweenness(
    network: Network,
    *,
    weight: str | None = None,
    normalized: bool = True,
    endpoints: bool = False,
) -> MethodResult:
    """Compute node betweenness centrality scores.

    Args:
        network: Normalized simple undirected network to score.
        weight: Optional edge attribute. Pass `None` for unweighted shortest
            paths. Path lengths follow the network's `weight_meaning`:
            ``1 / weight`` for strengths and the weight itself for distances.
        normalized: Whether NetworkX should normalize centrality scores.
        endpoints: Whether endpoints are included in path counts.

    Raises:
        ValidationError: If a configured weight is missing, non-numeric,
            boolean, non-finite, or does not define a positive distance.
    """

    _, distances = edge_weights_and_distances(
        network,
        weight=weight,
        method_name="node_betweenness",
    )
    centrality = node_betweenness_by_node_id(
        network,
        distances=distances,
        weighted=weight is not None,
        normalized=normalized,
        endpoints=endpoints,
    )

    rows: list[dict[str, Any]] = []
    for node_id in sorted(network.graph.nodes):
        rows.append(
            {
                "node_id": node_id,
                "node": network.node_id_to_original[node_id],
                "node_betweenness": centrality[node_id],
            }
        )

    statistics = pd.DataFrame(
        rows,
        columns=["node_id", "node", "node_betweenness"],
    )
    return MethodResult(
        method_name="node_betweenness",
        target="node",
        statistics=statistics,
        primary_statistic="node_betweenness",
        output_type="score",
        preferred_direction="higher",
        parameters={
            "weight": weight,
            "normalized": normalized,
            "endpoints": endpoints,
        },
        metadata=NODE_BETWEENNESS_METADATA,
        warnings=(),
    )
