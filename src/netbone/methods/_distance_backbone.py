"""Shared engine for the metric and ultrametric distance backbones.

An edge belongs to a distance backbone when no other path between its
endpoints is strictly shorter than the edge itself. The metric backbone
measures a path by the sum of its edge distances, and the ultrametric backbone
by its largest edge distance.

Every case can use the Semi-Triangular Local Pruning (STLP) algorithm of the
``distanceclosure`` package (Correia, Costa & Rocha): a Dijkstra search from
each node that stops once all of that node's neighbors are settled, removing
each edge that has a strictly shorter detour before the next search. Removing
such an edge never changes a shortest-path distance, so later searches stay
exact and get cheaper.

Undirected ultrametric backbones also have a faster equivalent: an edge is
dropped exactly when its endpoints are already joined by edges that are all
strictly shorter. A union-find pass over the edges, grouped by distance, finds
the same edges, ties included, and a Kruskal reconstruction tree gives the
bottleneck distance of every dropped edge.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Mapping
from itertools import groupby
from typing import Any, Literal

import pandas as pd

from netbone.methods._utils import edge_weights_and_distances
from netbone.network import EDGE_ID_ATTR, Network
from netbone.results import MethodResult

DistanceKind = Literal["metric", "ultrametric"]
Algorithm = Literal["auto", "stlp", "union_find"]

# Relative and absolute tolerance for metric ties, matching the shortest-path
# tie checks in link_salience and glanb. Sums of floating-point distances can
# differ from a direct distance in the last digits even when the two are equal.
_REL_TOL = 1e-12
_ABS_TOL = 1e-12

# Adjacency entry: (neighbor id, edge id, distance).
_Arc = tuple[int, int, float]


def _metric_join(path_length: float, distance: float) -> float:
    return path_length + distance


def _ultrametric_join(path_length: float, distance: float) -> float:
    return max(path_length, distance)


_JOINS: Mapping[str, Callable[[float, float], float]] = {
    "metric": _metric_join,
    "ultrametric": _ultrametric_join,
}


def compute_distance_backbone(
    network: Network,
    *,
    kind: DistanceKind,
    method_name: str,
    metadata: Mapping[str, object],
    weight: str,
    distance_transform: str,
    algorithm: Algorithm = "auto",
) -> MethodResult:
    """Score every edge against the metric or ultrametric distance backbone.

    Args:
        network: Normalized network to score.
        kind: ``"metric"`` sums edge distances along a path; ``"ultrametric"``
            takes the largest edge distance on a path.
        method_name: Registered method name, also the column prefix.
        metadata: Method metadata attached to the result.
        weight: Edge attribute to read.
        distance_transform: ``"inverse"`` or ``"identity"``.
        algorithm: Internal switch for tests. ``"auto"`` uses union-find for
            undirected ultrametric backbones and STLP otherwise.
    """

    weights, distances = edge_weights_and_distances(
        network,
        weight=weight,
        distance_transform=distance_transform,
        method_name=method_name,
    )
    if algorithm == "auto":
        algorithm = (
            "union_find" if kind == "ultrametric" and not network.directed else "stlp"
        )
    if algorithm == "union_find":
        if kind != "ultrametric" or network.directed:
            raise ValueError(
                "union_find only applies to undirected ultrametric backbones."
            )
        shortest = _union_find_shortest(network, distances)
    else:
        shortest = _stlp_shortest(
            network, distances, join=_JOINS[kind], tolerant=kind == "metric"
        )

    rows: list[dict[str, Any]] = []
    for source_id, target_id, attributes in sorted(
        network.graph.edges(data=True),
        key=lambda edge: edge[2][EDGE_ID_ATTR],
    ):
        edge_id = int(attributes[EDGE_ID_ATTR])
        distance = distances[edge_id]
        shortest_distance = shortest[edge_id]
        selected = _is_kept(distance, shortest_distance, tolerant=kind == "metric")
        if selected:
            shortest_distance = distance
        rows.append(
            {
                "edge_id": edge_id,
                "source_id": source_id,
                "target_id": target_id,
                "source": network.node_id_to_original[source_id],
                "target": network.node_id_to_original[target_id],
                f"{method_name}_weight": weights[edge_id],
                f"{method_name}_distance": distance,
                f"{method_name}_shortest_distance": shortest_distance,
                f"{method_name}_distortion": distance / shortest_distance,
                f"{method_name}_selected": 1.0 if selected else 0.0,
            }
        )

    columns = [
        "edge_id",
        "source_id",
        "target_id",
        "source",
        "target",
        f"{method_name}_weight",
        f"{method_name}_distance",
        f"{method_name}_shortest_distance",
        f"{method_name}_distortion",
        f"{method_name}_selected",
    ]
    return MethodResult(
        method_name=method_name,
        target="edge",
        statistics=pd.DataFrame(rows, columns=columns),
        primary_statistic=f"{method_name}_selected",
        output_type="score",
        preferred_direction="higher",
        parameters={"weight": weight, "distance_transform": distance_transform},
        metadata=metadata,
        warnings=(),
    )


def _is_kept(distance: float, shortest_distance: float, *, tolerant: bool) -> bool:
    """Keep an edge unless a detour is strictly shorter.

    Metric path lengths are sums, so ``tolerant`` treats values that differ
    only by rounding as ties. Ultrametric path lengths are edge distances
    themselves, so they are compared exactly.
    """

    if distance <= shortest_distance:
        return True
    return tolerant and math.isclose(
        distance, shortest_distance, rel_tol=_REL_TOL, abs_tol=_ABS_TOL
    )


def _stlp_shortest(
    network: Network,
    distances: Mapping[int, float],
    *,
    join: Callable[[float, float], float],
    tolerant: bool,
) -> dict[int, float]:
    """Return each edge's shortest-path distance with STLP.

    For each node in id order, run Dijkstra over the remaining edges until all
    of that node's out-neighbors are settled, then drop every out-edge with a
    strictly shorter detour from the working graph.
    """

    directed = network.directed
    adjacency: dict[int, dict[int, _Arc]] = {
        node_id: {} for node_id in network.graph.nodes
    }
    for source_id, target_id, attributes in network.graph.edges(data=True):
        edge_id = int(attributes[EDGE_ID_ATTR])
        arc_distance = distances[edge_id]
        adjacency[source_id][edge_id] = (target_id, edge_id, arc_distance)
        if not directed:
            adjacency[target_id][edge_id] = (source_id, edge_id, arc_distance)

    shortest: dict[int, float] = {}
    for node_id in sorted(adjacency):
        arcs = sorted(adjacency[node_id].values())
        if not arcs:
            continue
        settled = _dijkstra_to_neighbors(
            adjacency,
            node_id,
            targets={target_id for target_id, _, _ in arcs},
            join=join,
        )
        for target_id, edge_id, arc_distance in arcs:
            path_length = settled[target_id]
            previous = shortest.get(edge_id)
            shortest[edge_id] = (
                path_length if previous is None else min(previous, path_length)
            )
            if not _is_kept(arc_distance, path_length, tolerant=tolerant):
                del adjacency[node_id][edge_id]
                if not directed:
                    del adjacency[target_id][edge_id]
    return shortest


def _dijkstra_to_neighbors(
    adjacency: Mapping[int, Mapping[int, _Arc]],
    source_id: int,
    *,
    targets: set[int],
    join: Callable[[float, float], float],
) -> dict[int, float]:
    """Settle path lengths from a source until every target is settled."""

    remaining = set(targets)
    settled: dict[int, float] = {}
    best: dict[int, float] = {source_id: 0.0}
    queue: list[tuple[float, int]] = [(0.0, source_id)]
    while queue and remaining:
        path_length, node_id = heapq.heappop(queue)
        if node_id in settled:
            continue
        settled[node_id] = path_length
        remaining.discard(node_id)
        for neighbor_id, _, arc_distance in adjacency[node_id].values():
            if neighbor_id in settled:
                continue
            candidate = join(path_length, arc_distance)
            if candidate < best.get(neighbor_id, math.inf):
                best[neighbor_id] = candidate
                heapq.heappush(queue, (candidate, neighbor_id))
    return settled


def _union_find_shortest(
    network: Network,
    distances: Mapping[int, float],
) -> dict[int, float]:
    """Return each edge's bottleneck distance in an undirected graph.

    Edges are processed in groups of equal distance. Every edge in a group is
    checked before any is merged, so tied edges are all kept. Merges build a
    Kruskal reconstruction tree whose internal nodes carry the merge distance;
    the bottleneck distance between two nodes is the level of their lowest
    common ancestor.
    """

    node_ids = sorted(network.graph.nodes)
    parent: dict[int, int] = {node_id: node_id for node_id in node_ids}
    # Reconstruction tree: leaves are graph nodes; internal nodes get new ids.
    tree_of_root: dict[int, int] = {node_id: node_id for node_id in node_ids}
    tree_parent: dict[int, int] = {}
    tree_level: dict[int, float] = {}
    next_tree_id = (max(node_ids) + 1) if node_ids else 0

    def find(node_id: int) -> int:
        root = node_id
        while parent[root] != root:
            root = parent[root]
        while parent[node_id] != root:
            parent[node_id], node_id = root, parent[node_id]
        return root

    edges = sorted(
        (
            (distances[int(attributes[EDGE_ID_ATTR])], int(attributes[EDGE_ID_ATTR]))
            + (source_id, target_id)
            for source_id, target_id, attributes in network.graph.edges(data=True)
        ),
    )
    shortest: dict[int, float] = {}
    dropped: list[tuple[int, int, int]] = []
    for level, group_iter in groupby(edges, key=lambda edge: edge[0]):
        group = list(group_iter)
        for _, edge_id, source_id, target_id in group:
            if find(source_id) == find(target_id):
                dropped.append((edge_id, source_id, target_id))
            else:
                shortest[edge_id] = level
        for _, _, source_id, target_id in group:
            source_root = find(source_id)
            target_root = find(target_id)
            if source_root == target_root:
                continue
            merged = next_tree_id
            next_tree_id += 1
            tree_parent[tree_of_root[source_root]] = merged
            tree_parent[tree_of_root[target_root]] = merged
            tree_level[merged] = level
            parent[target_root] = source_root
            tree_of_root[source_root] = merged

    if dropped:
        lowest_common_ancestor = _ancestor_finder(tree_parent)
        for edge_id, source_id, target_id in dropped:
            shortest[edge_id] = tree_level[lowest_common_ancestor(source_id, target_id)]
    return shortest


def _ancestor_finder(tree_parent: Mapping[int, int]) -> Callable[[int, int], int]:
    """Return a binary-lifting lowest-common-ancestor lookup for a forest."""

    children: dict[int, list[int]] = {}
    for child, parent_id in tree_parent.items():
        children.setdefault(parent_id, []).append(child)
    roots = {parent_id for parent_id in children if parent_id not in tree_parent}

    depth: dict[int, int] = {}
    stack = [(root, 0) for root in roots]
    while stack:
        tree_id, tree_depth = stack.pop()
        depth[tree_id] = tree_depth
        stack.extend((child, tree_depth + 1) for child in children.get(tree_id, ()))

    levels = max(1, max(depth.values(), default=0).bit_length())
    jumps: list[dict[int, int]] = [
        {tree_id: tree_parent.get(tree_id, tree_id) for tree_id in depth}
    ]
    for _ in range(1, levels):
        previous = jumps[-1]
        jumps.append({tree_id: previous[previous[tree_id]] for tree_id in depth})

    def lowest_common_ancestor(first: int, second: int) -> int:
        if depth[first] < depth[second]:
            first, second = second, first
        difference = depth[first] - depth[second]
        for power in range(levels):
            if difference >> power & 1:
                first = jumps[power][first]
        if first == second:
            return first
        for power in reversed(range(levels)):
            if jumps[power][first] != jumps[power][second]:
                first = jumps[power][first]
                second = jumps[power][second]
        return jumps[0][first]

    return lowest_common_ancestor
