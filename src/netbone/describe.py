"""Plain-language descriptions of extracted backbones.

A description combines a method's guide with the settings that were used and
the backbone that came out: how much was kept, what the kept edges and nodes
mean, which groups they form, and at most two notes from the data. Fixed
templates write every sentence, so the same result always gives the same words.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

import networkx as nx

from netbone.exceptions import ConfigurationError
from netbone.methods._guides import has_guide, method_guide
from netbone.metrics.connectivity import component_sizes

if TYPE_CHECKING:
    from netbone.results import BackboneResult

DEFAULT_WORDS: Mapping[str, str] = MappingProxyType(
    {"nodes": "nodes", "edges": "edges", "weight": "weight"}
)
MAX_NOTES = 2
MAX_LISTED_GROUPS = 8
TITLE = "What this backbone means"

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
# A weight given as "number of trips" or "the amount of trade" reads better
# without its first words, as in "the most trips".
_COUNT_PREFIX = re.compile(r"^(?:the\s+)?(?:number|amount|count)\s+of\s+(?=\S)", re.I)
_OPERATOR_SYMBOLS = {
    "greater": ">",
    "greater_equal": "≥",
    "less": "<",
    "less_equal": "≤",
    "equal": "=",
    "not_equal": "≠",
}
_CORRECTION_LABELS = {
    "bonferroni": "Bonferroni",
    "holm": "Holm",
    "fdr_bh": "Benjamini–Hochberg",
}


@dataclass(frozen=True)
class BackboneDescription:
    """A short, deterministic description of one backbone.

    ``lines`` holds ``(label, text)`` pairs in reading order: ``Kept``,
    ``Edges`` and ``Nodes`` (``Nodes`` before ``Edges`` for node methods),
    ``Groups`` when edges were kept, and up to two ``Note`` lines.

    ``compact`` holds the same rows without the counts that a display already
    shows next to them (kept, total and group counts), as the web app uses.

    ``note_kinds`` names the rule behind each note, in order: ``leaf``,
    ``h_backbone``, ``unpredicted_leaf``, ``convergence``, ``ties`` or
    ``correction``.
    """

    lines: tuple[tuple[str, str], ...]
    component_sizes: tuple[int, ...] = ()
    words: Mapping[str, str] = field(default_factory=lambda: dict(DEFAULT_WORDS))
    compact: tuple[tuple[str, str], ...] = ()
    note_kinds: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "lines", tuple(tuple(line) for line in self.lines))
        object.__setattr__(self, "compact", tuple(tuple(line) for line in self.compact))
        object.__setattr__(self, "component_sizes", tuple(self.component_sizes))
        object.__setattr__(self, "words", MappingProxyType(dict(self.words)))
        object.__setattr__(self, "note_kinds", tuple(self.note_kinds))

    def __str__(self) -> str:
        return self.to_text()

    def text(self, label: str) -> str | None:
        """Return the text of the first line with this label, if any."""

        return next((text for name, text in self.lines if name == label), None)

    @property
    def notes(self) -> tuple[str, ...]:
        """Return the notes from the data, at most two."""

        return tuple(text for name, text in self.lines if name == "Note")

    def to_text(self) -> str:
        """Return the description as plain text, one ``Label: text`` per line."""

        return "\n".join(f"{label}: {text}" for label, text in self.lines)

    def to_markdown(self, *, title: str | None = None) -> str:
        """Return the description as a Markdown bullet list.

        Args:
            title: A heading to put above the list, such as ``TITLE``
                ("What this backbone means").
        """

        body = "\n".join(f"- **{label}:** {text}" for label, text in self.lines) + "\n"
        return f"# {title}\n\n{body}" if title else body

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible representation."""

        return {
            "lines": [{"label": label, "text": text} for label, text in self.lines],
            "compact": [{"label": label, "text": text} for label, text in self.compact],
            "component_sizes": list(self.component_sizes),
            "note_kinds": list(self.note_kinds),
            "words": dict(self.words),
        }


def describe_backbone(
    result: BackboneResult,
    *,
    nodes: str | None = None,
    edges: str | None = None,
    weight: str | None = None,
) -> BackboneDescription:
    """Describe a backbone in plain words.

    Args:
        result: The backbone to describe.
        nodes: What the nodes are, in the plural, such as ``"characters"``.
        edges: What the edges are, in the plural, such as ``"co-appearances"``.
        weight: What the weight measures, such as ``"shared chapters"``.

    Raises:
        ConfigurationError: If a word is not a string.
    """

    words = resolve_words(nodes=nodes, edges=edges, weight=weight)
    method_name = result.method_result.method_name
    guide = method_guide(method_name) if has_guide(method_name) else _generic_guide()
    context = _Context(result=result, guide=guide, words=words)

    found = _notes(context)
    notes = [("Note", note) for _, note in found]
    lines: list[tuple[str, str]] = [("Kept", _kept_line(context))]
    compact: list[tuple[str, str]] = []
    edges_meaning = context.fill(context.meaning["edges"])
    nodes_meaning = context.fill(context.meaning["nodes"])
    if result.selection.target == "node":
        lines.append(("Nodes", nodes_meaning))
        lines.append(("Edges", _node_target_edges_line(context)))
        compact.extend((("Nodes", nodes_meaning), ("Edges", edges_meaning)))
    else:
        lines.append(("Edges", edges_meaning))
        lines.append(("Nodes", _edge_target_nodes_line(context)))
        left_alone = _left_alone_sentence(context)
        compact.append(("Edges", edges_meaning))
        compact.append(
            ("Nodes", f"{nodes_meaning} {left_alone}" if left_alone else nodes_meaning)
        )
    groups = _groups_line(context)
    if groups:
        lines.append(("Groups", groups))
        compact.append(("Groups", _groups_line(context, compact=True)))
    lines.extend(notes)
    compact.extend(notes)
    return BackboneDescription(
        lines=tuple(lines),
        component_sizes=component_sizes(result.graph),
        words=words,
        compact=tuple(compact),
        note_kinds=tuple(kind for kind, _ in found),
    )


def resolve_words(
    *,
    nodes: str | None = None,
    edges: str | None = None,
    weight: str | None = None,
) -> dict[str, str]:
    """Return the words a description uses, with defaults for missing ones.

    A weight such as "number of trips" becomes "trips", so that sentences
    such as "the most trips" read well.
    """

    resolved: dict[str, str] = {}
    for key, value in (("nodes", nodes), ("edges", edges), ("weight", weight)):
        if value is not None and not isinstance(value, str):
            raise ConfigurationError(f"describe() parameter {key!r} must be a string.")
        text = " ".join((value or "").split())
        if key == "weight":
            text = _COUNT_PREFIX.sub("", text)
        resolved[key] = text or DEFAULT_WORDS[key]
    return resolved


def fill_template(
    template: str,
    words: Mapping[str, str],
    slots: Mapping[str, str] | None = None,
) -> str:
    """Fill a guide template with the reader's words and option slots.

    ``{nodes}``, ``{edges}`` and ``{weight}`` take the reader's words, and the
    capitalized forms start a sentence. Other names come from ``slots``, whose
    texts may hold the same placeholders.
    """

    slot_values = dict(slots or {})

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        lower = name[:1].lower() + name[1:]
        if lower in words:
            value = words[lower]
            return _capitalize(value) if name[:1].isupper() else value
        if name in slot_values:
            return fill_template(slot_values[name], words)
        raise ConfigurationError(
            f"Guide template uses an unknown placeholder {{{name}}}."
        )

    return _PLACEHOLDER.sub(replace, template)


@dataclass(frozen=True)
class _Context:
    result: BackboneResult
    guide: Mapping[str, object]
    words: Mapping[str, str]

    @property
    def meaning(self) -> Mapping[str, str]:
        meaning = self.guide.get("meaning", {})
        return meaning if isinstance(meaning, Mapping) else {}

    def fill(self, template: str) -> str:
        return fill_template(template, self.words, _slots(self))

    @property
    def target_words(self) -> str:
        key = "nodes" if self.result.selection.target == "node" else "edges"
        return self.words[key]


def _kept_line(context: _Context) -> str:
    result = context.result
    if result.selection.target == "node":
        kept = len(result.selection.selected_ids)
        total = result.original_graph.number_of_nodes()
    else:
        kept = result.graph.number_of_edges()
        total = result.original_graph.number_of_edges()
    label = context.guide.get("label") or result.method_result.metadata.get(
        "display_name", result.method_result.method_name
    )
    phrase = _filter_phrase(context)
    return (
        f"{_count(kept)} of {_count(total)} {context.target_words} "
        f"({_percent(kept, total)}), {label}{' ' + phrase if phrase else ''}."
    )


def _filter_phrase(context: _Context) -> str:
    result = context.result
    parameters = result.selection.parameters
    strategy = parameters.get("strategy")
    score_name = context.fill(str(context.guide.get("score_name") or "score"))
    output_type = result.method_result.output_type
    if strategy == "significance":
        phrase = f"at p < {_number(parameters.get('alpha'))}"
        correction = parameters.get("correction") or "none"
        if correction != "none":
            label = _CORRECTION_LABELS.get(str(correction), str(correction))
            phrase += f" with {label} correction"
        return phrase
    if strategy == "fraction":
        share = _share(parameters.get("fraction"))
        direction = parameters.get("direction")
        if output_type == "pvalue" and direction == "lower":
            return f"keeping the {share} with the lowest p-values"
        if direction == result.method_result.preferred_direction:
            return f"keeping the top {share} by {score_name}"
        return f"keeping the lowest {share} by {score_name}"
    if strategy == "threshold":
        if result.selection.statistic.endswith("_connected_selected"):
            return "using its connected selection"
        if context.guide.get("score_name") == "selection" and _keeps_marked(parameters):
            return "using its own selection"
        symbol = _OPERATOR_SYMBOLS.get(str(parameters.get("operator")), "?")
        name = "p" if output_type == "pvalue" else score_name
        return f"with {name} {symbol} {_number(parameters.get('value'))}"
    return ""


def _keeps_marked(parameters: Mapping[str, object]) -> bool:
    operator = parameters.get("operator")
    value = parameters.get("value")
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    if operator == "equal":
        return value == 1
    if operator == "greater_equal":
        return 0 < value <= 1
    if operator == "greater":
        return 0 <= value < 1
    return False


def _edge_target_nodes_line(context: _Context) -> str:
    original_count = context.result.original_graph.number_of_nodes()
    touching = sum(1 for _, degree in context.result.graph.degree() if degree > 0)
    nodes = context.words["nodes"]
    edges = context.words["edges"]
    if original_count and touching == original_count:
        return (
            f"All {_count(original_count)} {nodes} keep at least one of their {edges}."
        )
    if touching == 0:
        return (
            f"None of the {_count(original_count)} {nodes} keep any of their {edges}."
        )
    keeps = (
        f"keeps at least one of its {edges}"
        if touching == 1
        else f"keep at least one of their {edges}"
    )
    rest = _left_alone_sentence(context)
    return f"{_count(touching)} of {_count(original_count)} {nodes} {keeps}. {rest}"


def _left_alone_sentence(context: _Context) -> str:
    """Say how many nodes kept no edge and why, or nothing when none did."""

    original_count = context.result.original_graph.number_of_nodes()
    touching = sum(1 for _, degree in context.result.graph.degree() if degree > 0)
    left_alone = original_count - touching
    if left_alone <= 0:
        return ""
    if left_alone == 1:
        return "The other one is left alone."
    reason = context.fill(context.meaning.get("left_alone", "are left alone"))
    return f"The other {_count(left_alone)} {reason}."


def _node_target_edges_line(context: _Context) -> str:
    edge_count = context.result.graph.number_of_edges()
    edges = context.words["edges"]
    nodes = context.words["nodes"]
    if edge_count == 0:
        return f"No {edges} join the kept {nodes}."
    if edge_count == 1:
        return f"One of the original {edges} joins the kept {nodes}."
    if edge_count == 2:
        return f"The backbone keeps both original {edges} among the kept {nodes}."
    return (
        f"The backbone keeps all {_count(edge_count)} original {edges} among the "
        f"kept {nodes}."
    )


def _groups_line(context: _Context, *, compact: bool = False) -> str:
    graph = context.result.graph
    if graph.number_of_edges() == 0:
        return ""
    groups = _components(graph)
    sizes = [len(group) for group in groups]
    nodes = context.words["nodes"]
    edges = context.words["edges"]
    if context.result.selection.target == "node":
        text = _node_groups_text(context, groups)
    elif compact:
        text = _compact_groups_text(context, groups)
    elif len(sizes) == 1:
        text = f"The kept {edges} form one group of {_count(sizes[0])} {nodes}"
        center = _center(graph, groups[0])
        text += f", centered on {center}." if center else "."
    else:
        if len(sizes) <= MAX_LISTED_GROUPS:
            text = (
                f"The kept {edges} form {_count(len(sizes))} groups of "
                f"{_series(sizes)} {nodes}."
            )
        else:
            text = (
                f"The kept {edges} form {_count(len(sizes))} groups; the "
                f"{MAX_LISTED_GROUPS} largest have "
                f"{_series(sizes[:MAX_LISTED_GROUPS])} {nodes}."
            )
        centers = [_center(graph, group) for group in groups[:2]]
        if centers[0] and centers[1]:
            text += f" The largest centers on {centers[0]}, the next on {centers[1]}."
        elif centers[0]:
            text += f" The largest centers on {centers[0]}."
    extra = context.meaning.get("groups")
    if extra:
        text += " " + context.fill(str(extra))
    return text


def _compact_groups_text(context: _Context, groups: list[set[object]]) -> str:
    graph = context.result.graph
    nodes = context.words["nodes"]
    sizes = [len(group) for group in groups]
    if len(sizes) == 1:
        center = _center(graph, groups[0])
        return f"One group of {_count(sizes[0])} {nodes}" + (
            f", centered on {center}." if center else "."
        )
    listed = sizes[:MAX_LISTED_GROUPS]
    text = f"{_series(listed)} {nodes}"
    if len(sizes) > len(listed):
        others = len(sizes) - len(listed)
        text += f", and {_count(others)} smaller {'group' if others == 1 else 'groups'}"
    text += "."
    centers = [_center(graph, group) for group in groups[:2]]
    if centers[0] and centers[1]:
        text += f" The largest centers on {centers[0]}, the next on {centers[1]}."
    elif centers[0]:
        text += f" The largest centers on {centers[0]}."
    return text


def _node_groups_text(context: _Context, groups: list[set[object]]) -> str:
    graph = context.result.graph
    nodes = context.words["nodes"]
    alone = sum(1 for _, degree in graph.degree() if degree == 0)
    if len(groups) == 1 and not alone:
        center = _center(graph, groups[0])
        return f"The kept {nodes} form one group" + (
            f", centered on {center}." if center else "."
        )
    sizes = [len(group) for group in groups]
    text = (
        f"The kept {nodes} form one group of {_count(sizes[0])}"
        if len(sizes) == 1
        else f"The kept {nodes} form {_count(len(sizes))} groups of {_series(sizes)}"
    )
    if alone:
        text += f", and {_count(alone)} {'stands' if alone == 1 else 'stand'} alone"
    return text + "."


def _components(graph: nx.Graph) -> list[set[object]]:
    if graph.number_of_edges() == 0:
        return []
    undirected = graph.to_undirected(as_view=True) if graph.is_directed() else graph
    groups = [
        set(component)
        for component in nx.connected_components(undirected)
        if len(component) > 1
    ]
    return sorted(groups, key=lambda group: (-len(group), _first_label(group)))


def _first_label(group: set[object]) -> str:
    return min(str(node) for node in group)


def _center(graph: nx.Graph, group: set[object]) -> str | None:
    if len(group) < 3:
        return None
    undirected = graph.to_undirected(as_view=True) if graph.is_directed() else graph

    def strength(node: object) -> float:
        total = 0.0
        for _, _, attributes in undirected.edges(node, data=True):
            value = attributes.get("weight", 1.0)
            total += float(value) if isinstance(value, int | float) else 1.0
        return total

    best = max(
        group,
        key=lambda node: (undirected.degree(node), strength(node), _reverse_key(node)),
    )
    if undirected.degree(best) < 2:
        return None
    return str(best)


def _reverse_key(node: object) -> tuple[int, ...]:
    # Ties go to the label that sorts first, so negate each character code.
    return tuple(-ord(character) for character in str(node))


def _slots(context: _Context) -> dict[str, str]:
    slots: dict[str, str] = {}
    options = context.guide.get("options", {})
    if not isinstance(options, Mapping):
        return slots
    for key, option in options.items():
        if not isinstance(option, Mapping) or "slot" not in option:
            continue
        value = _option_value(context, key)
        values = option.get("values", {})
        entry = values.get(value) if isinstance(values, Mapping) else None
        if isinstance(entry, Mapping) and "slot" in entry:
            slots[str(option["slot"])] = str(entry["slot"])
    return slots


def _option_value(context: _Context, key: str) -> object:
    result = context.result
    parameters = result.method_result.parameters
    metadata = result.method_result.metadata
    if key == "mode":
        return _ranking_end(result)
    if key == "direction" and not result.original_graph.is_directed():
        return "total"
    if key in parameters:
        return parameters[key]
    return metadata.get(f"default_{key}")


def _ranking_end(result: BackboneResult) -> str:
    parameters = result.selection.parameters
    if parameters.get("strategy") == "fraction":
        return str(parameters.get("direction") or "higher")
    operator = str(parameters.get("operator") or "")
    return "lower" if operator.startswith("less") else "higher"


# Notes from the data. Each rule returns a sentence or an empty string, in the
# order they are tried; the first two that apply are kept.


def _notes(context: _Context) -> list[tuple[str, str]]:
    rules: tuple[tuple[str, Callable[[_Context], str]], ...] = (
        ("leaf", _leaf_note),
        ("h_backbone", _h_backbone_note),
        ("unpredicted_leaf", _unpredicted_leaf_note),
        ("convergence", _convergence_note),
        ("ties", _tie_note),
        ("correction", _correction_note),
    )
    notes: list[tuple[str, str]] = []
    for kind, rule in rules:
        note = rule(context)
        if note:
            notes.append((kind, note))
        if len(notes) == MAX_NOTES:
            break
    return notes


def _leaf_edges(result: BackboneResult) -> tuple[int, int]:
    """Return (edges touching a leaf, kept edges touching a leaf)."""

    original = result.original_graph
    undirected = (
        original.to_undirected(as_view=True) if original.is_directed() else original
    )
    leaves = {node for node, degree in undirected.degree() if degree == 1}
    if not leaves:
        return 0, 0
    total = sum(1 for u, v in original.edges() if u in leaves or v in leaves)
    kept = sum(1 for u, v in result.graph.edges() if u in leaves or v in leaves)
    return total, kept


def _leaf_note(context: _Context) -> str:
    result = context.result
    if result.method_result.method_name not in {"disparity", "lans"}:
        return ""
    parameters = result.method_result.parameters
    policy = parameters.get("leaf_policy", "zero")
    aggregation = parameters.get("pvalue_aggregation", "min")
    total, kept = _leaf_edges(result)
    if total == 0:
        return ""
    edges = context.words["edges"]
    nodes = context.words["nodes"]
    if policy == "zero" and aggregation == "min":
        if kept == 0:
            return ""
        backbone_edges = result.graph.number_of_edges()
        return (
            f"{_count(kept)} of the {_count(backbone_edges)} kept {edges} join "
            f"{nodes} that have no other {edges}. The leaf policy keeps them "
            "without a test."
        )
    if policy == "ignore":
        if kept == 0:
            outcome = "none of them is kept"
        elif kept == total:
            outcome = "all of them are kept"
        else:
            outcome = f"{_count(kept)} of them {'is' if kept == 1 else 'are'} kept"
        return (
            f"{_count(total)} {edges} end at {nodes} that have no other {edges}. "
            f"With the leaf policy set to ignore, the other end decides alone, and "
            f"{outcome}."
        )
    return ""


def _h_backbone_note(context: _Context) -> str:
    result = context.result
    if result.method_result.method_name != "h_backbone":
        return ""
    statistics = result.method_result.statistics
    if statistics.empty:
        return ""
    h_strength = float(statistics["h_backbone_h_strength"].iloc[0])
    h_bridge = float(statistics["h_backbone_h_bridge"].iloc[0])
    kept_ids = set(result.selection.selected_ids)
    kept = statistics[statistics["edge_id"].isin(kept_ids)]
    strong = (h_strength > 0) & (kept["h_backbone_weight"] >= h_strength)
    bridge = (h_bridge > 0) & (kept["h_backbone_bridge"] >= h_bridge)
    edges = context.words["edges"]
    weight = context.words["weight"]
    if h_strength <= 0:
        return (
            f"No {edges} pass as strong, because the h-index of the {weight} is 0; "
            f"{_count(int(bridge.sum()))} pass as bridges."
        )
    return (
        f"{_count(int(strong.sum()))} kept {edges} pass as strong ({weight} at "
        f"least {_number(h_strength)}) and {_count(int(bridge.sum()))} as bridges; "
        f"{_count(int((strong & bridge).sum()))} pass both."
    )


def _unpredicted_leaf_note(context: _Context) -> str:
    result = context.result
    if result.method_result.method_name != "link_prediction":
        return ""
    if _ranking_end(result) != "lower":
        return ""
    _, kept = _leaf_edges(result)
    if kept == 0:
        return ""
    edges = context.words["edges"]
    nodes = context.words["nodes"]
    return (
        f"{_count(kept)} of the {_count(result.graph.number_of_edges())} kept "
        f"{edges} end at {nodes} that have no other {edges}, so nothing else in "
        "the network predicts them."
    )


def _convergence_note(context: _Context) -> str:
    warnings = context.result.method_result.warnings
    if any("reached max_iterations" in warning for warning in warnings):
        return "The balancing did not fully converge, so the scores are approximate."
    return ""


def _tie_note(context: _Context) -> str:
    parameters = context.result.selection.parameters
    if parameters.get("strategy") != "fraction":
        return ""
    requested = parameters.get("requested_count")
    actual = parameters.get("actual_count")
    if not isinstance(requested, int) or not isinstance(actual, int):
        return ""
    if actual <= requested:
        return ""
    return (
        f"Ties at the cutoff kept {_count(actual)} {context.target_words} instead "
        f"of the {_count(requested)} asked for."
    )


def _correction_note(context: _Context) -> str:
    result = context.result
    parameters = result.selection.parameters
    if result.method_result.output_type != "pvalue":
        return ""
    if parameters.get("strategy") != "significance":
        return ""
    if (parameters.get("correction") or "none") != "none":
        return ""
    from netbone.filters.significance import apply_significance

    corrected = apply_significance(
        result.method_result,
        alpha=parameters.get("alpha", 0.05),
        statistic=result.selection.statistic,
        correction="holm",
    )
    count = len(corrected.selected_ids)
    kept = len(result.selection.selected_ids)
    if count == kept:
        return f"No correction was used; Holm keeps the same {_count(kept)}."
    if count == 0:
        return "No correction was used. With Holm, none remain."
    remain = f"{_count(count)} {context.target_words} remain"
    return f"No correction was used. With Holm, {remain}."


def _generic_guide() -> dict[str, object]:
    return {
        "label": "",
        "score_name": "score",
        "meaning": {
            "edges": "Kept {edges} passed the method's filter.",
            "nodes": "Kept {nodes} passed the method's filter.",
            "left_alone": "are left alone",
        },
        "options": {},
    }


def _capitalize(text: str) -> str:
    return text[:1].upper() + text[1:]


def _count(value: int) -> str:
    return f"{value:,}"


def _number(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return f"{int(value):,}"
    return f"{value:g}"


def _percent(part: int, total: int) -> str:
    if total <= 0 or part <= 0:
        return "0%"
    value = 100.0 * part / total
    if value >= 10 or math.isclose(value, round(value)):
        return f"{round(value):g}%"
    if value < 0.1:
        return "<0.1%"
    return f"{value:.1f}".rstrip("0").rstrip(".") + "%"


def _share(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value)
    percent = 100.0 * float(value)
    return f"{percent:.10g}%"


def _series(values: list[int]) -> str:
    texts = [_count(value) for value in values]
    if len(texts) == 1:
        return texts[0]
    return ", ".join(texts[:-1]) + " and " + texts[-1]
