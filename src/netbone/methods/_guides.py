"""Plain-language guides for the built-in scoring methods.

Each guide explains one method in five parts: what it keeps in one line, how
the score is computed, which filters fit, what the kept edges and nodes mean,
and what to watch out for. The library, the web app and the documentation
read these guides, so every explanation is written once.

Writing rules:

- ``summary`` and ``watch_out`` describe the method itself, in plain network
  words (edge, node, weight).
- ``score``, the ``meaning`` texts and the filter reasons speak about the
  reader's own data. They name things only through the placeholders
  ``{edges}``, ``{nodes}`` and ``{weight}`` (or ``{Edges}``, ``{Nodes}`` and
  ``{Weight}`` at the start of a sentence), always in the plural, so any words
  a reader gives, such as "co-appearances" or "shared chapters", read
  naturally.
- ``meaning["left_alone"]`` finishes the sentence "The other 46 ..." (or
  "Nodes left alone ..."), so it starts with a verb and has no final period.
  For node methods it describes the nodes left out.
- A meaning text may also hold one named slot, such as ``{ends}``, that an
  option fills in. ``options`` lists only the options that change the meaning.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Final

FILTER_ORDER: Final = ("significance", "threshold", "fraction", "default")
"""Filters every guide covers, in the order they are shown."""

FIT_LEVELS: Final = ("recommended", "works", "not_useful", "not_offered")
"""How well a filter fits a method.

``not_useful`` filters run but cannot give a meaningful result, so the web app
hides them. ``not_offered`` filters cannot run on the method's scores.
"""

GUIDE_PLACEHOLDERS: Final = ("edges", "nodes", "weight", "Edges", "Nodes", "Weight")


def _fit(fit: str, why: str) -> dict[str, str]:
    return {"fit": fit, "why": why}


_NOT_A_PVALUE = _fit("not_offered", "The score is not a p-value.")

_PVALUE_FILTERS: Final = {
    "significance": _fit(
        "recommended",
        "The scores are p-values, so the level α reads directly. Add a "
        "correction such as Holm when many {edges} are tested.",
    ),
    "threshold": _fit(
        "works",
        "Keeps p-values below your cutoff, the same as Significance without "
        "a correction.",
    ),
    "fraction": _fit(
        "works",
        "Keeps the share of {edges} with the lowest p-values, whether or not "
        "they are significant.",
    ),
    "default": _fit("works", "Significance at α = 0.05, without a correction."),
}

_SELECTION_FILTERS: Final = {
    "significance": _NOT_A_PVALUE,
    "threshold": _fit(
        "works",
        "Every score is 0 or 1, so any cutoff above 0 and up to 1 keeps the "
        "same {edges} as the method default.",
    ),
    "fraction": _fit(
        "not_useful",
        "Every score is 0 or 1, so a fraction keeps either the marked {edges} "
        "or all of them.",
    ),
    "default": _fit("recommended", "Keeps the {edges} the method marks."),
}


def _ranking_filters(items: str, *, default: str | None = None) -> dict[str, dict]:
    return {
        "significance": _NOT_A_PVALUE,
        "threshold": _fit(
            "works", "Use it when a score value means something for your data."
        ),
        "fraction": _fit(
            "recommended",
            f"The score has no natural cutoff, so keep a share of the top "
            f"{items}, 10% unless you change it.",
        ),
        "default": _fit("works", default or "Keep a fraction of 10%."),
    }


_ENDS_OPTION: Final = {
    "label": "Endpoint p-value",
    "slot": "ends",
    "values": {
        "min": {
            "slot": "at least one of their two {nodes}",
            "text": "The smaller end p-value counts, so one end is enough.",
        },
        "max": {
            "slot": "both of their {nodes}",
            "text": "The larger end p-value counts, so both ends must agree.",
        },
        "average": {
            "slot": "their two {nodes} on average",
            "text": "The two end p-values are averaged.",
        },
        "out": {
            "slot": "their source {nodes}, so they matter to the sender",
            "text": "Only the source end counts (directed networks).",
        },
        "in": {
            "slot": "their target {nodes}, so they matter to the receiver",
            "text": "Only the target end counts (directed networks).",
        },
    },
}

_LEAF_OPTION: Final = {
    "label": "Leaf policy",
    "values": {
        "zero": {
            "text": "A node with one edge counts that edge as significant. With "
            "minimum, every such node keeps its edge.",
        },
        "ignore": {
            "text": "A node with one edge gives no evidence, so the other end "
            "decides alone.",
        },
    },
}

_WEIGHT_MEANS_OPTION: Final = {
    "label": "Weight means",
    "values": {
        "inverse": {
            "text": "Larger weight is closer: distance is 1 / weight, so "
            "routes follow strong ties.",
        },
        "identity": {
            "text": "Weight is already a distance, so routes follow small weights.",
        },
    },
}


_GUIDES: Final[dict[str, dict[str, object]]] = {
    # Statistical methods
    "disparity": {
        "summary": "Keeps the edges that carry an unusually large share of the "
        "weight of the nodes they join.",
        "score": (
            "For each of the {edges}, Netbone takes its share of the total {weight} "
            "at each of its two {nodes} and compares it with a random split of that "
            "total, which gives one p-value per end. Endpoint p-value combines the "
            "two, and lower means stronger evidence."
        ),
        "score_name": "p",
        "filters": _PVALUE_FILTERS,
        "meaning": {
            "edges": "Kept {edges} carry an unusually large share of the "
            "{weight} of {ends}.",
            "nodes": (
                "Kept {nodes} have at least one of these {edges}, small ones included."
            ),
            "left_alone": (
                "have no {edges} that stand out, usually because they split their "
                "{weight} evenly"
            ),
        },
        "options": {"pvalue_aggregation": _ENDS_OPTION, "leaf_policy": _LEAF_OPTION},
        "watch_out": [
            "Without a correction, about 5% of edges with nothing special about "
            "them still pass at α = 0.05.",
            "With the zero leaf policy and minimum, every leaf keeps its edge, so "
            "a network with many leaves keeps many edges for that reason alone.",
        ],
    },
    "ecm": {
        "summary": "Keeps the edges heavier than a random network that keeps each "
        "node's number of edges and total weight.",
        "score": (
            "Netbone fits a random network that keeps, on average, the number of "
            "{edges} and the total {weight} of each of the {nodes} (the enhanced "
            "configuration model). The p-value is the chance that this model gives "
            "a pair of {nodes} at least its observed {weight}. Lower means stronger "
            "evidence."
        ),
        "score_name": "p",
        "filters": _PVALUE_FILTERS,
        "meaning": {
            "edges": "Kept {edges} carry more {weight} than a random network with "
            "the same number of {edges} and total {weight} at each of the {nodes} "
            "would give them.",
            "nodes": "Kept {nodes} have at least one of these {edges}.",
            "left_alone": ("have no {edges} heavier than the model expects"),
        },
        "options": {},
        "watch_out": [
            "Weights must be whole-number counts, and the network must be undirected.",
            "Busy nodes are expected to have heavy edges, so their edges need "
            "more weight to pass than the same edges between quiet nodes.",
        ],
    },
    "lans": {
        "summary": "Keeps the edges that take one of the largest shares of a "
        "node's weight, compared with that node's own other edges.",
        "score": (
            "For each of the {edges}, Netbone takes its share of the total {weight} "
            "at each of its two {nodes}. The p-value is the fraction of that end's "
            "{edges} with a larger share, so it is compared only with the other "
            "{edges} there, not with a random model. Endpoint p-value combines the "
            "two ends, and lower means stronger evidence."
        ),
        "score_name": "p",
        "filters": _PVALUE_FILTERS,
        "meaning": {
            "edges": "Kept {edges} take one of the largest shares of the "
            "{weight} of {ends}, compared with the other {edges} there.",
            "nodes": (
                "Kept {nodes} have at least one of these {edges}; with minimum, each "
                "keeps its top one."
            ),
            "left_alone": (
                "have no {edges} near the top of their shares at the ends that count"
            ),
        },
        "options": {"pvalue_aggregation": _ENDS_OPTION, "leaf_policy": _LEAF_OPTION},
        "watch_out": [
            "At α = 0.05, a node with 20 or fewer edges passes only its "
            "top-share edge and any tied with it, because the next one already "
            "has a p-value of at least 1/20.",
            "So the backbone is often close to each node's strongest edge, plus "
            "more edges at the busiest nodes.",
        ],
    },
    "marginal_likelihood": {
        "summary": "Keeps the edges with more interactions than the totals of "
        "their two nodes would predict.",
        "score": (
            "Netbone treats the total {weight} as interactions placed at random, each"
            " landing on a pair of {nodes} with odds set by the two {nodes}' totals. "
            "The p-value is the chance that one of the {edges} gets at least its "
            "observed {weight} this way (a binomial test). Lower means stronger "
            "evidence."
        ),
        "score_name": "p",
        "filters": _PVALUE_FILTERS,
        "meaning": {
            "edges": "Kept {edges} carry more {weight} than the totals of their "
            "two {nodes} would predict by chance.",
            "nodes": "Kept {nodes} have at least one of these {edges}.",
            "left_alone": (
                "have no {edges} above what their totals predict, which happens most "
                "to {nodes} low in total {weight}"
            ),
        },
        "options": {},
        "watch_out": [
            "Weights must be whole-number counts, and the unit matters: counting "
            "in smaller units makes every test stronger and keeps more edges.",
            "Without a correction it can keep many edges; Holm often shrinks the "
            "backbone sharply.",
        ],
    },
    "noise_corrected": {
        "summary": "Keeps the edges whose weight beats what their nodes' totals "
        "predict, by more than the expected noise.",
        "score": (
            "Netbone compares the {weight} of each of the {edges} with what the "
            "totals of its two {nodes} predict, which gives a lift between −1 and 1. "
            "A Bayesian estimate of the noise in that lift turns it into a z-score: "
            "how many standard deviations it sits above expectation. Higher means "
            "more surprising."
        ),
        "score_name": "z",
        "filters": {
            "significance": _fit(
                "not_offered", "The score is a z-score, not a p-value."
            ),
            "threshold": _fit(
                "recommended",
                "A z-score above 1.64 is about a one-sided 5% level, and 2.32 "
                "about 1%.",
            ),
            "fraction": _fit(
                "works", "Keeps the share of {edges} with the highest z-scores."
            ),
            "default": _fit("works", "Score cutoff at z > 1.64."),
        },
        "meaning": {
            "edges": "Kept {edges} carry clearly more {weight} than the totals "
            "of their two {nodes} predict, beyond the expected noise.",
            "nodes": "Kept {nodes} have at least one of these {edges}.",
            "left_alone": ("have no {edges} clearly above expectation"),
        },
        "options": {},
        "watch_out": [
            "Weights must be whole-number counts.",
            "On dense count data many pairs beat expectation, so it can keep "
            "most edges. Raise the cutoff, for example to 2.32, for a sparser "
            "backbone.",
        ],
    },
    "glanb": {
        "summary": "Keeps the edges that start an unusually large share of the "
        "shortest paths leaving a node, given how many edges that node has.",
        "score": (
            "From each of the {nodes}, Netbone finds the shortest routes to all the "
            "others, with distance 1 / {weight}, and counts the share whose first "
            "step uses each of its {edges}. At each end, that share becomes a p-value"
            " through (1 − share) to the power (number of {edges} − 1)^c, and the "
            "smaller of the two counts. {Nodes} with only one of the {edges} give no "
            "value. Lower means stronger evidence."
        ),
        "score_name": "p",
        "filters": _PVALUE_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are the first step of an unusually large "
            "share of the shortest routes leaving at least one of their "
            "{nodes}.",
            "nodes": "Kept {nodes} have at least one of these {edges}.",
            "left_alone": ("have no {edges} that carry many routes at either end"),
        },
        "options": {
            "c": {
                "label": "Degree influence",
                "text": "How much an end's number of edges counts. At 0 it does "
                "not count; larger values let edges at busy nodes pass more "
                "easily, so the backbone grows.",
            },
        },
        "watch_out": [
            "Degree influence (c) changes the result a lot and has no single "
            "right value, so compare a few values with a sweep.",
            "Weights always count as strength (distance 1 / weight). If larger "
            "weights mean longer links, run it unweighted or invert them first.",
        ],
    },
    # Structural selections
    "doubly_stochastic": {
        "summary": "Keeps the strongest edges once every node's total weight is "
        "balanced to the same value, adding edges until each part of the "
        "network is connected.",
        "score": (
            "Netbone puts the {weight} in a matrix, adds a small smoothing value to "
            "every pair of {nodes}, and rescales rows and columns in turn until every"
            " total is 1 (Sinkhorn balancing). The score of each of the {edges} is "
            "its balanced {weight}. The method default then adds {edges} from the "
            "highest score down until each original component is connected."
        ),
        "score_name": "balanced score",
        "filters": {
            "significance": _NOT_A_PVALUE,
            "threshold": _fit(
                "works",
                "Cuts the balanced score directly, which can split groups apart.",
            ),
            "fraction": _fit(
                "works",
                "Keeps the top share of balanced scores, which can split groups apart.",
            ),
            "default": _fit(
                "recommended",
                "Adds the highest balanced scores until each part of the network "
                "is connected again.",
            ),
        },
        "meaning": {
            "edges": "Kept {edges} are strong for their {nodes}, not just large: "
            "every total is balanced to the same value before they are compared.",
            "nodes": (
                "With the method default, all {nodes} stay and every part of the "
                "network stays connected."
            ),
            "left_alone": (
                "lost all their {edges} to a score cutoff or a fraction; the method "
                "default leaves none alone"
            ),
        },
        "options": {},
        "watch_out": [
            "The method default can keep most edges: it stops only when every "
            "part is connected, and the last edge to join may score low.",
            "If the balancing does not converge, Netbone warns and the scores "
            "are approximate; a slightly larger smoothing value helps.",
        ],
    },
    "h_backbone": {
        "summary": "Keeps the edges that are either strong or important "
        "bridges, each judged by an h-index cutoff.",
        "score": (
            "Netbone keeps the {edges} that pass either of two h-index tests, scoring"
            " them 1 and the rest 0. Strong: at least h in {weight}, where h of the "
            "{edges} have h or more. Bridge: a share of shortest routes at least as "
            "high as the h-index of all those shares."
        ),
        "score_name": "selection",
        "filters": _SELECTION_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are either among the heaviest, by the h-index "
            "of the {weight}, or carry many shortest routes between {nodes}.",
            "nodes": (
                "Kept {nodes} sit at the ends of these {edges}: usually a small core "
                "plus a few bridge ends."
            ),
            "left_alone": ("have no {edges} heavy enough or busy enough to pass"),
        },
        "options": {"distance_transform": _WEIGHT_MEANS_OPTION},
        "watch_out": [
            "The strength cutoff depends on the weight units. Weights below 1, "
            "such as shares, give h = 0 and nothing passes as strong, while "
            "multiplying every weight by 10 can keep several times as many "
            "edges.",
            "Bridges are found on shortest routes, so Weight means matters.",
        ],
    },
    "maximum_spanning_forest": {
        "summary": "Keeps the strongest edges that connect each part of the "
        "network without any cycle.",
        "score": (
            "Netbone sorts the {edges} from the most {weight} to the least and adds "
            "each one unless it would close a cycle (Kruskal's algorithm). Ties keep "
            "the input order. Chosen {edges} score 1, the rest 0."
        ),
        "score_name": "selection",
        "filters": _SELECTION_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are the strongest set that still connects "
            "every part of the network, with exactly one route between any two "
            "{nodes}.",
            "nodes": "All {nodes} stay, and each part of the network becomes one tree.",
            "left_alone": ("had no {edges} to begin with"),
        },
        "options": {},
        "watch_out": [
            "A tree has no cycles, so triangles and tight groups disappear. The "
            "Planar Maximally Filtered Graph keeps some of them.",
            "Equal weights are common with counts, and then the input order "
            "decides which tied edge is kept.",
        ],
    },
    "multiple_linkage": {
        "summary": "Keeps each node's few dominant edges, found by fitting how "
        "its weight is spread.",
        "score": (
            "For each of the {nodes}, Netbone sorts its {edges} by {weight} and tries"
            " keeping the top 1, 2, 3 and so on. It compares the real shares of "
            "{weight} with an ideal where the kept ones have equal shares, and picks "
            "the best fit (coefficient of determination). {Edges} that either end "
            "picks score 1, the rest 0."
        ),
        "score_name": "selection",
        "filters": _SELECTION_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are among the few dominant links of at least "
            "one of their {nodes}.",
            "nodes": ("All {nodes} with any {weight} keep their dominant {edges}."),
            "left_alone": ("have only {edges} without {weight}"),
        },
        "options": {},
        "watch_out": [
            "A node whose weights are all equal picks every edge, so busy nodes "
            "with flat weights can keep many.",
            "Either end can pick an edge, so the backbone is usually connected "
            "and fairly large.",
        ],
    },
    "planar_maximally_filtered_graph": {
        "summary": "Keeps the strongest edges that still let the network be "
        "drawn on a flat surface without crossings.",
        "score": (
            "Netbone sorts the {edges} from the most {weight} to the least and adds "
            "each one if the network can still be drawn on a plane without crossings."
            " Ties keep the input order. Chosen {edges} score 1, the rest 0."
        ),
        "score_name": "selection",
        "filters": _SELECTION_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are the strongest set that can be drawn "
            "without crossings. Unlike a spanning tree, it keeps triangles.",
            "nodes": "All {nodes} stay, and each part of the network stays connected.",
            "left_alone": ("had no {edges} to begin with"),
        },
        "options": {},
        "watch_out": [
            "A planar graph holds up to 3n − 6 edges for n nodes, so on sparse "
            "networks it keeps most edges.",
            "Equal weights are common with counts, and then the input order "
            "decides which tied edge is kept.",
        ],
    },
    "primary_linkage": {
        "summary": "Keeps each node's strongest edge.",
        "score": (
            "Each of the {nodes} picks the one of its {edges} with the most {weight},"
            " with ties broken by input order. {Edges} that at least one end picks "
            "score 1, the rest 0."
        ),
        "score_name": "selection",
        "filters": _SELECTION_FILTERS,
        "meaning": {
            "edges": "Kept {edges} are the strongest link of at least one of "
            "their {nodes}.",
            "nodes": ("All {nodes} keep the strongest of their {edges}."),
            "left_alone": ("had no {edges} to begin with"),
            "groups": "Each group is a tree that hangs from one pair of {nodes} "
            "that pick each other.",
        },
        "options": {},
        "watch_out": [
            "Each node picks one edge, so the backbone is a forest of small "
            "trees, often in many pieces.",
            "Ties in weight are broken by input order.",
        ],
    },
    # Paths and neighborhoods
    "edge_betweenness": {
        "summary": "Keeps the edges that carry the most shortest routes between "
        "pairs of nodes.",
        "score": (
            "For every pair of {nodes}, Netbone finds the shortest routes between "
            "them, by default with distance 1 / {weight}, and gives each of the "
            "{edges} on them a share. The score adds this up over all pairs, so "
            "{edges} that many routes squeeze through score highest."
        ),
        "score_name": "betweenness",
        "filters": _ranking_filters("{edges}"),
        "meaning": {
            "edges": "Kept {edges} carry the most shortest routes between "
            "{nodes}, often bridges between groups.",
            "nodes": "Kept {nodes} are the ends of these busy {edges}.",
            "left_alone": (
                "sit off the main routes, inside groups or on the fringe of the network"
            ),
        },
        "options": {"distance_transform": _WEIGHT_MEANS_OPTION},
        "watch_out": [
            "Every edge to a node with only one edge carries the same score, so "
            "ties at the cutoff can return more edges than the fraction asks.",
            "Weight means matters: by default routes follow strong ties.",
        ],
    },
    "gspar": {
        "summary": "Keeps the edges whose two nodes share many neighbors.",
        "score": (
            "Netbone compares the neighbors of the two {nodes} joined by each of the "
            "{edges}: the score is the number they share divided by the number of "
            "distinct neighbors (Jaccard similarity). Netbone ignores the {weight}."
        ),
        "score_name": "Jaccard similarity",
        "filters": _ranking_filters("{edges}"),
        "meaning": {
            "edges": "Kept {edges} join {nodes} with many neighbors in common, "
            "so they sit inside tight groups.",
            "nodes": "Kept {nodes} belong to these tight groups.",
            "left_alone": (
                "share few neighbors with any partner, such as bridges and {nodes} on"
                " the fringe of the network"
            ),
            "groups": "The backbone tends to split into the network's dense groups.",
        },
        "options": {},
        "watch_out": [
            "Bridges between groups share no neighbors and score 0, so the "
            "backbone breaks the network into pieces.",
            "Weights are ignored: a heavy edge between nodes with few common "
            "neighbors scores low.",
        ],
    },
    "link_prediction": {
        "summary": "Keeps the edges the rest of the network predicts best (high "
        "similarity) or worst (low similarity).",
        "score": (
            "Netbone removes each of the {edges} in turn and asks how strongly the "
            "rest of the network predicts it. Preferential attachment multiplies the "
            "total {weight} of the two {nodes}, shortest path uses 1 / the length of "
            "the shortest other route, and local path counts weighted 2- and 3-step "
            "paths. Extraction target picks the high or the low end."
        ),
        "score_name": "similarity",
        "filters": {
            **_ranking_filters(
                "{edges}", default="Keep a fraction of 10%, at the chosen end."
            ),
            "fraction": _fit(
                "recommended",
                "The score has no natural cutoff, so keep a share of the {edges} "
                "at the chosen end, 10% unless you change it.",
            ),
        },
        "meaning": {
            "edges": "Kept {edges} are {mode}.",
            "nodes": "Kept {nodes} are the ends of these {edges}.",
            "left_alone": (
                "have none of their {edges} at the chosen end of the ranking"
            ),
        },
        "options": {
            "mode": {
                "label": "Extraction target",
                "slot": "mode",
                "values": {
                    "higher": {
                        "slot": "well predicted by the rest of the network: "
                        "redundant ties inside groups or between busy {nodes}",
                        "text": "High similarity keeps the edges the network "
                        "predicts best.",
                    },
                    "lower": {
                        "slot": "poorly predicted by the rest of the network: "
                        "surprising ties such as bridges and links to small "
                        "{nodes}",
                        "text": "Low similarity keeps the edges the network "
                        "predicts worst.",
                    },
                },
            },
            "similarity": {
                "label": "Similarity index",
                "values": {
                    "preferential_attachment": {
                        "text": "Scores ties between busy nodes highest.",
                    },
                    "shortest_path": {
                        "text": "Asks whether another short route joins the two ends.",
                    },
                    "local_path": {
                        "text": "Counts the short detours between the two ends.",
                    },
                },
            },
        },
        "watch_out": [
            "Choose the end on purpose: high similarity keeps the dense core, "
            "low similarity keeps surprising links, and the two can share no "
            "edges at all.",
            "Low similarity always keeps the edges of nodes that have only one "
            "edge, since nothing else predicts them.",
        ],
    },
    "link_prediction_iforest": {
        "summary": "Keeps the edges whose link-prediction scores look the most "
        "unusual.",
        "score": (
            "Netbone computes the chosen link-prediction similarities for each of the"
            " {edges} and fits an Isolation Forest to them. {Edges} that random "
            "splits isolate quickly get a high anomaly score. Unusual can mean "
            "unusually high, unusually low, or an odd mix."
        ),
        "score_name": "anomaly score",
        "filters": _ranking_filters("{edges}"),
        "meaning": {
            "edges": "Kept {edges} have the most unusual similarity profile: "
            "unusually high, low, or an odd mix.",
            "nodes": "Kept {nodes} are the ends of these {edges}.",
            "left_alone": ("have only typical {edges}"),
        },
        "options": {
            "similarities": {
                "label": "Similarities",
                "text": "The similarities you choose decide what counts as "
                "unusual. With preferential attachment alone, the most unusual "
                "edges are mostly those between the busiest nodes.",
            },
        },
        "watch_out": [
            "Needs scikit-learn.",
            "The forest is random: Random seed fixes it, and another seed can "
            "change some of the kept edges.",
        ],
    },
    "link_salience": {
        "summary": "Keeps the edges that the shortest-path trees of many nodes use.",
        "score": (
            "From each of the {nodes}, Netbone builds its shortest-path tree, by "
            "default with distance 1 / {weight}. The salience of each of the {edges} "
            "is the share of {nodes} whose tree uses it, from 0 to 1."
        ),
        "score_name": "salience",
        "filters": {
            "significance": _NOT_A_PVALUE,
            "threshold": _fit(
                "recommended",
                "Salience is the share of {nodes} whose shortest-path tree uses "
                "the edge, so 0.5 means half of them.",
            ),
            "fraction": _fit(
                "works", "Keeps the share of {edges} with the highest salience."
            ),
            "default": _fit("works", "Score cutoff at salience ≥ 0.5."),
        },
        "meaning": {
            "edges": "Kept {edges} lie on the shortest-path trees of many "
            "{nodes}: routes that much of the network relies on.",
            "nodes": "Kept {nodes} are the ends of these routes, usually one "
            "connected core.",
            "left_alone": ("have no {edges} that many shortest-path trees use"),
        },
        "options": {"distance_transform": _WEIGHT_MEANS_OPTION},
        "watch_out": [
            "Scores gather near 0 and near 1, so any cutoff between about 0.2 "
            "and 0.8 gives almost the same backbone.",
            "Weight means matters: by default routes follow strong ties.",
        ],
    },
    # Node measures
    "modularity_backbone": {
        "summary": "Keeps the nodes whose removal changes the network's "
        "communities the most.",
        "score": (
            "Netbone finds communities once (Louvain). It then removes each of the "
            "{nodes} with its {edges}, keeps everyone else in their community, and "
            "measures how much modularity changes. Score picks the size of that "
            "change or its sign."
        ),
        "score_name": "modularity change",
        "filters": _ranking_filters("{nodes}"),
        "meaning": {
            "nodes": "Kept {nodes} {vitality}.",
            "edges": "The backbone keeps all original {edges} among the kept {nodes}.",
            "left_alone": ("change the communities less when removed"),
        },
        "options": {
            "vitality": {
                "label": "Score",
                "slot": "vitality",
                "values": {
                    "absolute": {
                        "slot": "change the communities most when removed, "
                        "whether they hold a community together or link "
                        "communities",
                        "text": "Ranks by the size of the change, so community "
                        "cores and links between communities both rank high.",
                    },
                    "signed": {
                        "slot": "hold their community together the most",
                        "text": "Keeps the sign, so community cores rank high and "
                        "links between communities rank low.",
                    },
                },
            },
        },
        "watch_out": [
            "The communities come from one Louvain run: Random seed fixes it, and "
            "another seed can change the scores.",
            "With the default score, the kept nodes mix community cores and the "
            "links between communities; the signed score tells them apart.",
        ],
    },
    "node_betweenness": {
        "summary": "Keeps the nodes that lie on the most shortest routes between "
        "other nodes.",
        "score": (
            "For every pair of {nodes}, Netbone finds the shortest routes, by default"
            " with distance 1 / {weight}, and credits each of the {nodes} in between."
            " The score is the share of routes that pass through it."
        ),
        "score_name": "betweenness",
        "filters": _ranking_filters("{nodes}"),
        "meaning": {
            "nodes": "Kept {nodes} are the brokers: many shortest routes between "
            "other {nodes} pass through them.",
            "edges": "The backbone keeps all original {edges} among the kept {nodes}.",
            "left_alone": ("are rarely on the routes between others"),
        },
        "options": {
            "distance_transform": _WEIGHT_MEANS_OPTION,
            "endpoints": {
                "label": "Count endpoints",
                "text": "Also credits the routes that start or end at a node, "
                "which lifts busy nodes on the fringe of the network.",
            },
        },
        "watch_out": [
            "Kept brokers may not touch each other, so the backbone can fall "
            "into pieces.",
            "Weight means matters: by default routes follow strong ties.",
        ],
    },
    "node_degree": {
        "summary": "Keeps the nodes with the most edges.",
        "score": (
            "The score of each of the {nodes} is its number of {edges}. Netbone "
            "ignores the {weight}."
        ),
        "score_name": "degree",
        "filters": _ranking_filters("{nodes}"),
        "meaning": {
            "nodes": "Kept {nodes} have the most {edges}: the hubs.",
            "edges": "The backbone keeps all original {edges} among the kept {nodes}.",
            "left_alone": ("have fewer {edges}"),
        },
        "options": {},
        "watch_out": [
            "Many nodes share a degree, so ties at the cutoff can return more "
            "nodes than the fraction asks.",
            "It counts edges, not their weight; Node Strength adds up the weight.",
        ],
    },
    "node_strength": {
        "summary": "Keeps the nodes with the largest total weight.",
        "score": (
            "The score of each of the {nodes} is its total {weight}. On directed "
            "networks, Strength direction counts incoming, outgoing or both."
        ),
        "score_name": "strength",
        "filters": _ranking_filters("{nodes}"),
        "meaning": {
            "nodes": "Kept {nodes} {strength}.",
            "edges": "The backbone keeps all original {edges} among the kept {nodes}.",
            "left_alone": ("are lower in total {weight}"),
        },
        "options": {
            "direction": {
                "label": "Strength direction",
                "slot": "strength",
                "values": {
                    "total": {
                        "slot": "carry the most {weight} in total",
                        "text": "Counts all weight, in and out.",
                    },
                    "in": {
                        "slot": "receive the most {weight}",
                        "text": "Counts incoming weight (directed networks).",
                    },
                    "out": {
                        "slot": "send the most {weight}",
                        "text": "Counts outgoing weight (directed networks).",
                    },
                },
            },
        },
        "watch_out": [
            "A few heavy edges can outrank many light ones, so a node with one "
            "strong partner can beat a hub.",
        ],
    },
    # Baselines
    "edge_weight": {
        "summary": "Keeps the heaviest edges: the plain baseline to compare "
        "other methods with.",
        "score": (
            "The score of each of the {edges} is its {weight}. Without a weight, "
            "all of them score 1."
        ),
        "score_name": "{weight}",
        "filters": {
            "significance": _NOT_A_PVALUE,
            "threshold": _fit(
                "recommended", "A cutoff on {weight} gives the clearest baseline."
            ),
            "fraction": _fit(
                "works", "Keeps the share of {edges} with the most {weight}."
            ),
            "default": _fit(
                "not_offered", "There is no default cutoff, so choose one."
            ),
        },
        "meaning": {
            "edges": "Kept {edges} have the most {weight}.",
            "nodes": "Kept {nodes} have at least one of these heavy {edges}.",
            "left_alone": (
                "have only light {edges}, which is common for {nodes} with few of them"
            ),
        },
        "options": {},
        "watch_out": [
            "One cutoff for the whole network favors big nodes: small ones lose "
            "all their edges, even their most important one. Disparity and LANS "
            "judge each node on its own scale.",
            "Equal weights are common with counts, so a fraction can return "
            "more edges than it asks.",
        ],
    },
}

_LABELS: Final = {
    "disparity": "Disparity",
    "ecm": "Enhanced Configuration Model",
    "lans": "LANS",
    "marginal_likelihood": "Marginal Likelihood",
    "noise_corrected": "Noise Corrected",
    "glanb": "GLANB",
    "doubly_stochastic": "Doubly Stochastic",
    "h_backbone": "h-Backbone",
    "maximum_spanning_forest": "Maximum Spanning Forest",
    "multiple_linkage": "Multiple Linkage",
    "planar_maximally_filtered_graph": "Planar Maximally Filtered Graph",
    "primary_linkage": "Primary Linkage",
    "edge_betweenness": "Edge Betweenness",
    "gspar": "GSPAR",
    "link_prediction": "Link Prediction",
    "link_prediction_iforest": "Link Prediction Isolation Forest",
    "link_salience": "Link Salience",
    "node_betweenness": "Node Betweenness",
    "node_degree": "Node Degree",
    "node_strength": "Node Strength",
    "modularity_backbone": "Modularity Backbone",
    "edge_weight": "Edge Weight",
}
"""Short method names, as the web app shows them."""

_FAMILIES: Final = {
    "statistical": (
        "disparity",
        "ecm",
        "lans",
        "marginal_likelihood",
        "noise_corrected",
        "glanb",
    ),
    "structural": (
        "doubly_stochastic",
        "h_backbone",
        "maximum_spanning_forest",
        "multiple_linkage",
        "planar_maximally_filtered_graph",
        "primary_linkage",
    ),
    "paths": (
        "edge_betweenness",
        "gspar",
        "link_prediction",
        "link_prediction_iforest",
        "link_salience",
    ),
    "nodes": (
        "modularity_backbone",
        "node_betweenness",
        "node_degree",
        "node_strength",
    ),
    "baselines": ("edge_weight",),
}
FAMILY_LABELS: Final = {
    "statistical": "Statistical methods",
    "structural": "Structural selections",
    "paths": "Paths and neighborhoods",
    "nodes": "Node measures",
    "baselines": "Baselines",
}
"""Method families, in the order and words of the web app's catalog."""


def has_guide(name: str) -> bool:
    """Return whether a built-in method has a guide."""

    return name in _GUIDES


def method_guide(name: str) -> dict[str, object]:
    """Return a copy of one method's guide as JSON-compatible data.

    Raises:
        KeyError: If the method has no guide.
    """

    guide = deepcopy(_GUIDES[name])
    family = next(key for key, names in _FAMILIES.items() if name in names)
    return {"label": _LABELS[name], "family": family, **guide}


def guide_names() -> tuple[str, ...]:
    """Return the methods that have a guide, in catalog order."""

    return tuple(name for names in _FAMILIES.values() for name in names)
