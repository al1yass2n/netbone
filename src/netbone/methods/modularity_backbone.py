# Implements the modularity backbone of Rajeh, Savonnet, Leclercq, and Cherifi
# (2022). Nodes are scored by modularity vitality (Magelinski, Bartulovic, and
# Carley 2021) on a Louvain partition (Blondel et al. 2008).
"""Modularity backbone scoring method."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import networkx as nx
import pandas as pd

from netbone._tolerance import is_tie
from netbone.exceptions import ConfigurationError
from netbone.methods._references import reference_metadata
from netbone.methods._utils import edge_weights
from netbone.network import Network
from netbone.results import MethodResult

MODULARITY_BACKBONE_METADATA: dict[str, object] = {
    "name": "modularity_backbone",
    "display_name": "Modularity Backbone",
    "target": "node",
    "output_type": "score",
    "primary_statistic": "modularity_backbone_score",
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
    "default_random_state": 0,
    "default_vitality": "absolute",
    "vitality_options": ("absolute", "signed"),
    **reference_metadata("modularity_backbone"),
}

_LOUVAIN_WEIGHT = "_netbone_modularity_weight"


def compute_modularity_backbone(
    network: Network,
    *,
    weight: str | None = None,
    random_state: int = 0,
    vitality: str = "absolute",
) -> MethodResult:
    """Score nodes by the change in modularity when they are removed.

    Louvain finds the communities once. Each node's vitality is the modularity
    of the full network minus the modularity after the node and its edges are
    removed, with the other nodes keeping their communities. A positive
    vitality marks a node that holds its community together, and a negative
    one marks a node that links communities.

    Args:
        network: Normalized simple undirected network to score.
        weight: Edge attribute with positive weights, or `None` to count each
            edge once.
        random_state: Seed for the Louvain community search.
        vitality: `absolute` (default) scores by the size of the change, so
            both kinds of node rank high. `signed` keeps the sign, so nodes
            inside communities rank high and nodes between them rank low.

    Raises:
        ConfigurationError: If `random_state` is not an integer or
            `vitality` is not `absolute` or `signed`.
        ValidationError: If a configured weight is missing, not positive, or
            not finite.
    """

    if not isinstance(random_state, int) or isinstance(random_state, bool):
        raise ConfigurationError(
            "modularity_backbone parameter 'random_state' must be an integer."
        )
    if vitality not in {"absolute", "signed"}:
        raise ConfigurationError(
            "modularity_backbone parameter 'vitality' must be 'absolute' or 'signed'."
        )
    weights = edge_weights(
        network,
        weight=weight,
        method_name="modularity_backbone",
        require_positive=True,
    )

    graph = nx.Graph()
    graph.add_nodes_from(sorted(network.graph.nodes))
    for edge_id, edge_weight in sorted(weights.items()):
        source_id, target_id = network.edge_id_to_endpoints[edge_id]
        graph.add_edge(source_id, target_id, **{_LOUVAIN_WEIGHT: edge_weight})

    communities = nx.community.louvain_communities(
        graph, weight=_LOUVAIN_WEIGHT, seed=random_state
    )
    ordered = sorted((sorted(members) for members in communities), key=min)
    membership = {
        node_id: index for index, members in enumerate(ordered) for node_id in members
    }
    vitalities = _modularity_vitalities(graph, membership)
    modularity = vitalities.pop(None)

    rows: list[dict[str, Any]] = []
    for node_id in sorted(network.graph.nodes):
        value = vitalities[node_id]
        rows.append(
            {
                "node_id": node_id,
                "node": network.node_id_to_original[node_id],
                "modularity_backbone_community": membership[node_id],
                "modularity_backbone_vitality": value,
                "modularity_backbone_score": (
                    value if vitality == "signed" else abs(value)
                ),
            }
        )

    statistics = pd.DataFrame(
        rows,
        columns=[
            "node_id",
            "node",
            "modularity_backbone_community",
            "modularity_backbone_vitality",
            "modularity_backbone_score",
        ],
    )
    return MethodResult(
        method_name="modularity_backbone",
        target="node",
        statistics=statistics,
        primary_statistic="modularity_backbone_score",
        output_type="score",
        preferred_direction="higher",
        parameters={
            "weight": weight,
            "random_state": random_state,
            "vitality": vitality,
        },
        metadata={
            **MODULARITY_BACKBONE_METADATA,
            "modularity": modularity,
            "community_count": len(ordered),
        },
        warnings=(),
    )


def _modularity_vitalities(
    graph: nx.Graph,
    membership: dict[int, int],
) -> dict[int | None, float]:
    """Return each node's vitality, plus the full modularity under key `None`.

    Removing node i takes its strength out of the total weight, its links to
    its own community out of that community's internal weight, and its links
    to every community out of that community's total strength. Only the
    communities next to i change, so each node costs time linear in its degree.
    """

    total = 0.0
    internal: defaultdict[int, float] = defaultdict(float)
    strength_by_community: defaultdict[int, float] = defaultdict(float)
    strengths: dict[int, float] = {node_id: 0.0 for node_id in graph.nodes}
    for source_id, target_id, edge_weight in graph.edges(data=_LOUVAIN_WEIGHT):
        total += edge_weight
        strengths[source_id] += edge_weight
        strengths[target_id] += edge_weight
        if membership[source_id] == membership[target_id]:
            internal[membership[source_id]] += edge_weight
    for node_id, node_strength in strengths.items():
        strength_by_community[membership[node_id]] += node_strength

    internal_sum = sum(internal.values())
    squared_sum = sum(value * value for value in strength_by_community.values())
    modularity = _modularity(internal_sum, squared_sum, total)

    vitalities: dict[int | None, float] = {None: modularity}
    for node_id in graph.nodes:
        own = membership[node_id]
        links: defaultdict[int, float] = defaultdict(float)
        for neighbor_id, attributes in graph[node_id].items():
            links[membership[neighbor_id]] += attributes[_LOUVAIN_WEIGHT]
        reduced: dict[int, float] = {
            community: strength_by_community[community] - link_weight
            for community, link_weight in links.items()
        }
        reduced[own] = (
            strength_by_community[own] - strengths[node_id] - links.get(own, 0.0)
        )
        reduced_squared_sum = squared_sum + sum(
            value * value - strength_by_community[community] ** 2
            for community, value in reduced.items()
        )
        remaining = total - strengths[node_id]
        # Rounding can leave a tiny total when every edge touched the node.
        if is_tie(remaining, 0.0, scale=total):
            remaining = 0.0
        without = _modularity(
            internal_sum - links.get(own, 0.0), reduced_squared_sum, remaining
        )
        vitalities[node_id] = modularity - without
    return vitalities


def _modularity(internal_sum: float, squared_sum: float, total: float) -> float:
    if total <= 0.0:
        return 0.0
    return internal_sum / total - squared_sum / (4.0 * total * total)
