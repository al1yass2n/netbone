"""H-backbone scoring method."""

from __future__ import annotations

from typing import Any

import pandas as pd

from netbone._tolerance import at_least
from netbone.methods._references import reference_metadata
from netbone.methods._utils import (
    WEIGHT_MEANING_AWARE,
    edge_betweenness_by_edge_id,
    edge_strength,
    edge_weights_and_distances,
    h_index,
)
from netbone.network import EDGE_ID_ATTR, Network
from netbone.results import MethodResult

H_BACKBONE_METADATA: dict[str, object] = {
    "name": "h_backbone",
    "display_name": "H-Backbone",
    "target": "edge",
    "output_type": "score",
    "primary_statistic": "h_backbone_selected",
    "preferred_direction": "higher",
    "supports_directed": False,
    "supports_weighted": True,
    "requires_weights": True,
    "weight_mode": "required",
    "requires_positive_weights": True,
    "supports_multigraph": False,
    "supports_self_loops": False,
    "default_filter": "threshold",
    "default_filter_parameters": {
        "value": 1.0,
        "operator": "equal",
    },
    "default_weight": "auto",
    "weight_meanings": WEIGHT_MEANING_AWARE,
    **reference_metadata("h_backbone"),
}


def compute_h_backbone(
    network: Network,
    *,
    weight: str = "weight",
) -> MethodResult:
    """Mark edges passing the h-strength or h-bridge threshold.

    The h-strength threshold is taken over edge strengths and the h-bridge
    threshold over shortest-path betweenness. Both follow the network's
    `weight_meaning`: on a strength network the strength is the weight and
    path length is ``1 / weight``; on a distance network the path length is
    the weight and the strength is ``1 / weight``.
    """

    weights, distances = edge_weights_and_distances(
        network,
        weight=weight,
        method_name="h_backbone",
    )
    strengths = {
        edge_id: edge_strength(value, weight_meaning=network.meaning_of(weight))
        for edge_id, value in weights.items()
    }
    betweenness = edge_betweenness_by_edge_id(
        network,
        distances=distances,
        weighted=True,
        normalized=False,
    )
    node_count = network.graph.number_of_nodes()
    bridges = {
        edge_id: value / node_count if node_count else 0.0
        for edge_id, value in betweenness.items()
    }
    h_strength_threshold = h_index(list(strengths.values()))
    h_bridge_threshold = h_index(list(bridges.values()))

    rows: list[dict[str, Any]] = []
    for source_id, target_id, attributes in sorted(
        network.graph.edges(data=True),
        key=lambda edge: edge[2][EDGE_ID_ATTR],
    ):
        edge_id = int(attributes[EDGE_ID_ATTR])
        selected = (
            h_strength_threshold > 0
            and at_least(strengths[edge_id], h_strength_threshold)
        ) or (h_bridge_threshold > 0 and at_least(bridges[edge_id], h_bridge_threshold))
        rows.append(
            {
                "edge_id": edge_id,
                "source_id": source_id,
                "target_id": target_id,
                "source": network.node_id_to_original[source_id],
                "target": network.node_id_to_original[target_id],
                "h_backbone_weight": weights[edge_id],
                "h_backbone_strength": strengths[edge_id],
                "h_backbone_bridge": bridges[edge_id],
                "h_backbone_h_strength": h_strength_threshold,
                "h_backbone_h_bridge": h_bridge_threshold,
                "h_backbone_selected": 1.0 if selected else 0.0,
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
            "h_backbone_weight",
            "h_backbone_strength",
            "h_backbone_bridge",
            "h_backbone_h_strength",
            "h_backbone_h_bridge",
            "h_backbone_selected",
        ],
    )
    return MethodResult(
        method_name="h_backbone",
        target="edge",
        statistics=statistics,
        primary_statistic="h_backbone_selected",
        output_type="score",
        preferred_direction="higher",
        parameters={"weight": weight},
        metadata=H_BACKBONE_METADATA,
        warnings=(),
    )
