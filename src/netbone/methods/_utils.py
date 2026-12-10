"""Shared helpers for built-in scoring methods."""

from __future__ import annotations

import math
from collections.abc import Mapping
from heapq import heappop, heappush
from itertools import count
from numbers import Real

from netbone._tolerance import at_least, is_tie
from netbone.exceptions import ValidationError
from netbone.network import EDGE_ID_ATTR, Network


def edge_weights(
    network: Network,
    *,
    weight: str | None,
    method_name: str,
    require_positive: bool = False,
    require_nonnegative: bool = False,
    require_integer: bool = False,
) -> dict[int, float]:
    """Return finite numeric edge weights keyed by stable edge id."""

    weights: dict[int, float] = {}
    for source_id, target_id, attributes in network.graph.edges(data=True):
        edge_id = int(attributes[EDGE_ID_ATTR])
        if weight is None:
            edge_weight = 1.0
        else:
            edge_weight = numeric_edge_weight(
                attributes,
                weight=weight,
                source_id=source_id,
                target_id=target_id,
            )
        validate_weight_constraints(
            edge_weight,
            source_id=source_id,
            target_id=target_id,
            method_name=method_name,
            require_positive=require_positive,
            require_nonnegative=require_nonnegative,
            require_integer=require_integer,
        )
        weights[edge_id] = edge_weight
    return weights


def integer_edge_weights(
    network: Network,
    *,
    weight: str,
    method_name: str,
    require_positive: bool = True,
) -> dict[int, int]:
    """Return finite integral edge weights keyed by stable edge id."""

    values = edge_weights(
        network,
        weight=weight,
        method_name=method_name,
        require_positive=require_positive,
        require_nonnegative=not require_positive,
        require_integer=True,
    )
    return {edge_id: int(value) for edge_id, value in values.items()}


def numeric_edge_weight(
    attributes: Mapping[str, object],
    *,
    weight: str,
    source_id: int,
    target_id: int,
) -> float:
    """Read one finite numeric edge weight."""

    if weight not in attributes:
        raise ValidationError(
            f"Edge ({source_id}, {target_id}) is missing required weight "
            f"attribute {weight!r}."
        )
    value = attributes[weight]
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValidationError(
            f"Weight attribute {weight!r} on edge ({source_id}, {target_id}) "
            "must be numeric."
        )
    edge_weight = float(value)
    if not math.isfinite(edge_weight):
        raise ValidationError(
            f"Weight attribute {weight!r} on edge ({source_id}, {target_id}) "
            "must be finite."
        )
    return edge_weight


def validate_weight_constraints(
    edge_weight: float,
    *,
    source_id: int,
    target_id: int,
    method_name: str,
    require_positive: bool = False,
    require_nonnegative: bool = False,
    require_integer: bool = False,
) -> None:
    """Validate common method-specific weight constraints."""

    if require_positive and edge_weight <= 0.0:
        raise ValidationError(
            f"Weight on edge ({source_id}, {target_id}) must be positive for "
            f"{method_name} scoring."
        )
    if require_nonnegative and edge_weight < 0.0:
        raise ValidationError(
            f"Weight on edge ({source_id}, {target_id}) must be non-negative for "
            f"{method_name} scoring."
        )
    if require_integer and not edge_weight.is_integer():
        raise ValidationError(
            f"Weight on edge ({source_id}, {target_id}) must be an integer count "
            f"for {method_name} scoring."
        )


WEIGHT_MEANING_AWARE: tuple[str, ...] = ("distance", "strength")
"""``weight_meanings`` metadata for methods that read the network's meaning."""

REMOVED_DISTANCE_TRANSFORM = (
    "The 'distance_transform' parameter was removed in netbone 0.4.0. What the "
    "weights mean is now set once on the network: load it with "
    "weight_meaning='distance' when larger weights mean longer or costlier "
    "links (the old distance_transform='identity'), or keep the default "
    "weight_meaning='strength' (the old distance_transform='inverse'). To turn "
    "strengths into distances yourself, use netbone.to_distance(network)."
)


def edge_weights_and_distances(
    network: Network,
    *,
    weight: str | None,
    method_name: str,
) -> tuple[dict[int, float], dict[int, float]]:
    """Return edge weights and shortest-path lengths by edge id.

    Path lengths follow the network's weight meaning: ``1 / weight`` for
    strengths and the weight itself for distances. Unweighted runs use length
    one for every edge.
    """

    weights = edge_weights(
        network,
        weight=weight,
        method_name=method_name,
    )
    if weight is None:
        return weights, dict.fromkeys(weights, 1.0)
    distances: dict[int, float] = {}
    for edge_id, edge_weight in weights.items():
        source_id, target_id = network.edge_id_to_endpoints[edge_id]
        distances[edge_id] = edge_distance(
            edge_weight,
            source_id=source_id,
            target_id=target_id,
            weight_meaning=network.meaning_of(weight),
            method_name=method_name,
        )
    return weights, distances


def edge_distance(
    edge_weight: float,
    *,
    source_id: int,
    target_id: int,
    weight_meaning: str,
    method_name: str,
) -> float:
    """Convert one edge weight into a shortest-path length."""

    if weight_meaning == "distance":
        if edge_weight <= 0.0:
            raise ValidationError(
                f"Weight on edge ({source_id}, {target_id}) must be a positive "
                f"distance for {method_name}, because the network's weights "
                "are distances."
            )
        return edge_weight
    if edge_weight <= 0.0:
        raise ValidationError(
            f"Weight on edge ({source_id}, {target_id}) must be positive for "
            f"{method_name}, because the network's weights are strengths and "
            "shortest paths use 1 / weight as length."
        )
    return 1.0 / edge_weight


def edge_strength(
    edge_weight: float,
    *,
    weight_meaning: str,
) -> float:
    """Return how strong an edge is: the weight, or ``1 / weight`` for distances."""

    if weight_meaning == "distance":
        return 1.0 / edge_weight
    return edge_weight


def edge_betweenness_by_edge_id(
    network: Network,
    *,
    distances: Mapping[int, float],
    weighted: bool,
    normalized: bool,
) -> dict[int, float]:
    """Return shortest-path edge betweenness by stable edge id.

    Paths whose lengths tie up to rounding all count as shortest paths (see
    `netbone._tolerance`). Scaling matches `networkx.edge_betweenness_centrality`
    on an undirected graph.
    """

    adjacency, pair_by_edge_id = _undirected_adjacency(
        network, distances=distances, weighted=weighted
    )
    raw: dict[tuple[int, int], float] = {pair: 0.0 for pair in pair_by_edge_id.values()}
    for source_id in adjacency:
        order, predecessors, path_counts = _shortest_path_dag(adjacency, source_id)
        dependency = dict.fromkeys(order, 0.0)
        while order:
            node_id = order.pop()
            coefficient = (1.0 + dependency[node_id]) / path_counts[node_id]
            for predecessor_id in predecessors[node_id]:
                share = path_counts[predecessor_id] * coefficient
                raw[_pair(predecessor_id, node_id)] += share
                dependency[predecessor_id] += share

    node_count = len(adjacency)
    scale = _betweenness_scale(node_count, normalized=normalized, pairs=node_count)
    return {
        edge_id: raw[pair] * scale if scale is not None else raw[pair]
        for edge_id, pair in pair_by_edge_id.items()
    }


def node_betweenness_by_node_id(
    network: Network,
    *,
    distances: Mapping[int, float],
    weighted: bool,
    normalized: bool,
    endpoints: bool,
) -> dict[int, float]:
    """Return shortest-path node betweenness by node id.

    Paths whose lengths tie up to rounding all count as shortest paths (see
    `netbone._tolerance`). Scaling matches `networkx.betweenness_centrality`
    on an undirected graph.
    """

    adjacency, _pairs = _undirected_adjacency(
        network, distances=distances, weighted=weighted
    )
    raw = dict.fromkeys(adjacency, 0.0)
    for source_id in adjacency:
        order, predecessors, path_counts = _shortest_path_dag(adjacency, source_id)
        if endpoints:
            raw[source_id] += len(order) - 1
        dependency = dict.fromkeys(order, 0.0)
        while order:
            node_id = order.pop()
            coefficient = (1.0 + dependency[node_id]) / path_counts[node_id]
            for predecessor_id in predecessors[node_id]:
                dependency[predecessor_id] += path_counts[predecessor_id] * coefficient
            if node_id != source_id:
                raw[node_id] += dependency[node_id] + (1.0 if endpoints else 0.0)

    node_count = len(adjacency)
    pairs = node_count if endpoints else node_count - 1
    scale = _betweenness_scale(node_count, normalized=normalized, pairs=pairs)
    return {
        node_id: value * scale if scale is not None else value
        for node_id, value in raw.items()
    }


def _pair(left: int, right: int) -> tuple[int, int]:
    return (left, right) if left <= right else (right, left)


def _undirected_adjacency(
    network: Network,
    *,
    distances: Mapping[int, float],
    weighted: bool,
) -> tuple[dict[int, dict[int, float]], dict[int, tuple[int, int]]]:
    # Reciprocal directed edges share one undirected edge, and the distance of
    # the later edge id wins, as it did when this was a networkx.Graph.
    adjacency: dict[int, dict[int, float]] = {
        node_id: {} for node_id in network.graph.nodes
    }
    pair_by_edge_id: dict[int, tuple[int, int]] = {}
    for edge_id, (source_id, target_id) in network.edge_id_to_endpoints.items():
        distance = float(distances[edge_id]) if weighted else 1.0
        adjacency[source_id][target_id] = distance
        adjacency[target_id][source_id] = distance
        pair_by_edge_id[edge_id] = _pair(source_id, target_id)
    return adjacency, pair_by_edge_id


def _shortest_path_dag(
    adjacency: Mapping[int, Mapping[int, float]],
    source_id: int,
) -> tuple[list[int], dict[int, list[int]], dict[int, float]]:
    """Run Dijkstra from one source and keep every tied shortest path.

    Returns the nodes in the order they were settled, the predecessors of each
    node on its shortest paths, and the number of shortest paths to each node.
    """

    order: list[int] = []
    predecessors: dict[int, list[int]] = {node_id: [] for node_id in adjacency}
    path_counts = dict.fromkeys(adjacency, 0.0)
    path_counts[source_id] = 1.0
    settled: dict[int, float] = {}
    tentative: dict[int, float] = {source_id: 0.0}
    sequence = count()
    queue: list[tuple[float, int, int, int]] = [
        (0.0, next(sequence), source_id, source_id)
    ]
    while queue:
        distance, _, predecessor_id, node_id = heappop(queue)
        if node_id in settled:
            continue
        path_counts[node_id] += path_counts[predecessor_id]
        order.append(node_id)
        settled[node_id] = distance
        for neighbor_id, edge_length in adjacency[node_id].items():
            if neighbor_id in settled:
                continue
            candidate = distance + edge_length
            known = tentative.get(neighbor_id)
            if known is None or (candidate < known and not is_tie(candidate, known)):
                tentative[neighbor_id] = candidate
                heappush(queue, (candidate, next(sequence), node_id, neighbor_id))
                path_counts[neighbor_id] = 0.0
                predecessors[neighbor_id] = [node_id]
            elif is_tie(candidate, known):
                path_counts[neighbor_id] += path_counts[node_id]
                predecessors[neighbor_id].append(node_id)
    return order, predecessors, path_counts


def _betweenness_scale(
    node_count: int, *, normalized: bool, pairs: int
) -> float | None:
    # `pairs` counts the nodes a path through v can end at: every node when
    # endpoints count, one fewer otherwise. Matches networkx's _rescale for an
    # undirected graph with every node as a source.
    if pairs < 2:
        return None
    if normalized:
        return 1.0 / (pairs * (pairs - 1))
    return 0.5


def h_index(values: list[float]) -> int:
    """Return the largest h such that at least h values are >= h, ties included."""

    threshold = 0
    for rank, value in enumerate(sorted(values, reverse=True), start=1):
        if at_least(value, rank):
            threshold = rank
        else:
            break
    return threshold


def binomial_upper_tail(
    *,
    observed: int,
    trials: int,
    probability: float,
    inclusive: bool,
) -> float:
    """Return P[X >= observed] or P[X > observed] for X ~ Binomial(n, p)."""

    if trials < 0:
        raise ValueError("Binomial trials must be non-negative.")
    if probability < 0.0 or probability > 1.0 or not math.isfinite(probability):
        raise ValueError("Binomial probability must be finite and between 0 and 1.")

    start = observed if inclusive else observed + 1
    if start <= 0:
        return 1.0
    if start > trials:
        return 0.0
    if probability == 0.0:
        return 0.0
    if probability == 1.0:
        return 1.0 if start <= trials else 0.0

    mode = int(math.floor((trials + 1) * probability))
    if start > mode:
        return _binomial_upper_tail_from_start(
            start=start,
            trials=trials,
            probability=probability,
        )

    lower_tail = _binomial_lower_tail_to_end(
        end=start - 1,
        trials=trials,
        probability=probability,
    )
    return max(0.0, min(1.0, 1.0 - lower_tail))


def _binomial_upper_tail_from_start(
    *,
    start: int,
    trials: int,
    probability: float,
) -> float:
    current = _binomial_pmf(start, trials=trials, probability=probability)
    total = current
    odds = probability / (1.0 - probability)
    for value in range(start, trials):
        if current == 0.0:
            break
        current *= (trials - value) / (value + 1) * odds
        total += current
        if total >= 1.0:
            return 1.0
    return max(0.0, min(1.0, total))


def _binomial_lower_tail_to_end(
    *,
    end: int,
    trials: int,
    probability: float,
) -> float:
    if end < 0:
        return 0.0
    current = _binomial_pmf(end, trials=trials, probability=probability)
    total = current
    inverse_odds = (1.0 - probability) / probability
    for value in range(end, 0, -1):
        if current == 0.0:
            break
        current *= value / (trials - value + 1) * inverse_odds
        total += current
        if total >= 1.0:
            return 1.0
    return max(0.0, min(1.0, total))


def _binomial_pmf(
    value: int,
    *,
    trials: int,
    probability: float,
) -> float:
    log_probability = (
        math.lgamma(trials + 1)
        - math.lgamma(value + 1)
        - math.lgamma(trials - value + 1)
        + value * math.log(probability)
        + (trials - value) * math.log1p(-probability)
    )
    return math.exp(log_probability) if log_probability > -745.0 else 0.0
