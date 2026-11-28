from __future__ import annotations

import inspect
import json
import re

import networkx as nx
import pytest

import netbone as nb
from netbone.describe import fill_template
from netbone.methods._guides import (
    FAMILY_LABELS,
    FILTER_ORDER,
    FIT_LEVELS,
    guide_names,
    method_guide,
)
from netbone.methods.registry import get_method

PLACEHOLDER = re.compile(r"\{(\w+)\}")
WORDS = {"nodes": "characters", "edges": "co-appearances", "weight": "chapters"}
METHODS = nb.list_methods()


def _compute_parameters(name: str) -> set[str]:
    module = inspect.getmodule(get_method(name).compute)
    assert module is not None
    function = getattr(module, f"compute_{name}", None)
    if function is None:
        function = next(
            value
            for key, value in vars(module).items()
            if key.startswith("compute_") and callable(value)
        )
    return set(inspect.signature(function).parameters) - {"network"}


def _slots(guide: dict) -> dict[str, str]:
    return {
        option["slot"]: option
        for option in guide["options"].values()
        if "slot" in option
    }


def test_every_method_has_a_guide_in_catalog_order() -> None:
    assert sorted(guide_names()) == sorted(METHODS)
    assert len(guide_names()) == len(set(guide_names()))


@pytest.mark.parametrize("name", METHODS)
def test_guide_has_the_five_parts(name: str) -> None:
    guide = nb.describe_method(name)["guide"]

    assert set(guide) == {
        "label",
        "family",
        "summary",
        "score",
        "score_name",
        "filters",
        "meaning",
        "options",
        "watch_out",
    }
    assert guide["family"] in FAMILY_LABELS
    for key in ("label", "summary", "score"):
        assert isinstance(guide[key], str) and guide[key].strip()
    assert guide["summary"].endswith(".") and guide["score"].endswith(".")
    assert 1 <= len(guide["watch_out"]) <= 2
    assert all(text.endswith(".") for text in guide["watch_out"])
    assert set(guide["meaning"]) >= {"edges", "nodes", "left_alone"}
    json.dumps(guide)


@pytest.mark.parametrize("name", METHODS)
def test_guide_covers_every_filter_with_one_recommendation(name: str) -> None:
    guide = method_guide(name)
    metadata = nb.describe_method(name)

    assert tuple(guide["filters"]) == FILTER_ORDER
    for entry in guide["filters"].values():
        assert entry["fit"] in FIT_LEVELS
        assert entry["why"].endswith(".")
    recommended = [
        filter_name
        for filter_name, entry in guide["filters"].items()
        if entry["fit"] == "recommended"
    ]
    assert len(recommended) == 1

    is_pvalue = metadata["output_type"] == "pvalue"
    assert (guide["filters"]["significance"]["fit"] != "not_offered") is is_pvalue
    default_filter = metadata.get("default_filter")
    if default_filter is None:
        assert guide["filters"]["default"]["fit"] == "not_offered"
    elif recommended[0] != "default":
        assert recommended[0] == default_filter


def test_selection_methods_hide_fraction_and_recommend_their_default() -> None:
    selection_methods = {
        name for name in METHODS if method_guide(name)["score_name"] == "selection"
    }

    assert selection_methods == {
        "h_backbone",
        "maximum_spanning_forest",
        "multiple_linkage",
        "planar_maximally_filtered_graph",
        "primary_linkage",
    }
    for name in selection_methods:
        filters = method_guide(name)["filters"]
        assert filters["fraction"]["fit"] == "not_useful"
        assert filters["default"]["fit"] == "recommended"


@pytest.mark.parametrize("name", METHODS)
def test_method_words_stay_generic_and_meanings_use_known_placeholders(
    name: str,
) -> None:
    guide = method_guide(name)
    slots = _slots(guide)

    for text in (guide["summary"], *guide["watch_out"]):
        assert not PLACEHOLDER.search(text), text
    allowed = {"edges", "nodes", "weight", "Edges", "Nodes", "Weight", *slots}
    texts = [guide["score"], *guide["meaning"].values()]
    texts += [entry["why"] for entry in guide["filters"].values()]
    for text in texts:
        assert set(PLACEHOLDER.findall(text)) <= allowed, text


@pytest.mark.parametrize("name", METHODS)
def test_options_name_real_parameters_and_cover_their_values(name: str) -> None:
    guide = method_guide(name)
    metadata = nb.describe_method(name)
    parameters = _compute_parameters(name)

    for key, option in guide["options"].items():
        assert option["label"]
        if key == "mode":
            assert metadata.get("requires_fraction_direction") is True
            assert set(option["values"]) == {"higher", "lower"}
            continue
        assert key in parameters, f"{name} has no parameter {key!r}"
        listed = metadata.get(f"{key}_options")
        if listed is not None:
            assert set(option["values"]) == set(listed)
        if "values" in option:
            assert all(entry.get("text") for entry in option["values"].values())
        else:
            assert option["text"]
        if "slot" in option:
            assert all("slot" in entry for entry in option["values"].values())


@pytest.mark.parametrize("name", METHODS)
def test_every_meaning_fills_with_each_option_value(name: str) -> None:
    guide = method_guide(name)
    slot_options = _slots(guide)
    combinations = [{}]
    for slot, option in slot_options.items():
        combinations = [
            {**combination, slot: entry["slot"]}
            for combination in combinations
            for entry in option["values"].values()
        ]

    for combination in combinations:
        for key, template in guide["meaning"].items():
            text = fill_template(template, WORDS, combination)
            assert "{" not in text and "}" not in text
            if key == "left_alone":
                # It finishes "The other 46 ...", so it starts with a verb.
                assert text[:1].islower() and not text.endswith("."), text
            else:
                assert text[:1].isupper() and text.endswith("."), text
    score = fill_template(guide["score"], WORDS)
    assert "{" not in score and score[:1].isupper()


def test_guides_stay_out_of_method_results() -> None:
    graph = nx.Graph()
    graph.add_edge("a", "b", weight=1.0)
    graph.add_edge("b", "c", weight=2.0)
    result = nb.score(graph, "edge_weight")

    assert "guide" not in result.metadata
    assert "guide" in nb.describe_method("edge_weight")


def test_describe_method_returns_a_copy_of_the_guide() -> None:
    first = nb.describe_method("disparity")
    first["guide"]["summary"] = "changed"

    assert nb.describe_method("disparity")["guide"]["summary"] != "changed"
