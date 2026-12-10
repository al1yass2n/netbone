"""Ultrametric Distance Backbone scoring method."""

from __future__ import annotations

from netbone.methods._distance_backbone import compute_distance_backbone
from netbone.methods._references import reference_metadata
from netbone.methods._utils import DISTANCE_TRANSFORMS
from netbone.network import Network
from netbone.results import MethodResult

ULTRAMETRIC_DISTANCE_BACKBONE_METADATA: dict[str, object] = {
    "name": "ultrametric_distance_backbone",
    "display_name": "Ultrametric Distance Backbone",
    "target": "edge",
    "output_type": "score",
    "primary_statistic": "ultrametric_distance_backbone_selected",
    "preferred_direction": "higher",
    "supports_directed": True,
    "directed_semantics": "outgoing_bottleneck_paths",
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
    "default_distance_transform": "inverse",
    "distance_transform_options": tuple(sorted(DISTANCE_TRANSFORMS)),
    **reference_metadata("ultrametric_distance_backbone"),
}


def compute_ultrametric_distance_backbone(
    network: Network,
    *,
    weight: str = "weight",
    distance_transform: str = "inverse",
) -> MethodResult:
    """Mark edges on the ultrametric distance backbone and report their distortion.

    A path's length is the largest edge distance along it. An edge is kept when no
    other path between its endpoints is strictly shorter. Distortion is the
    edge's distance divided by the shortest-path distance between its
    endpoints: 1 for kept edges and above 1 for the rest.
    """

    return compute_distance_backbone(
        network,
        kind="ultrametric",
        method_name="ultrametric_distance_backbone",
        metadata=ULTRAMETRIC_DISTANCE_BACKBONE_METADATA,
        weight=weight,
        distance_transform=distance_transform,
    )
