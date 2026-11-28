"""MkDocs hook that writes two sections of every method page from its guide.

The library keeps one guide per method, and Python, the web app and these docs
all read it, so the three say the same thing. A method page asks for a section
with a marker comment:

- ``<!-- netbone:filters -->`` becomes "Which filters fit";
- ``<!-- netbone:meaning -->`` becomes "What the backbone means", with the
  options that change it and what to watch out for.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Mapping
from typing import Any

import netbone as nb
from netbone.describe import DEFAULT_WORDS, fill_template
from netbone.methods import registry

MARKER = re.compile(r"<!-- netbone:(filters|meaning) -->")
FILTER_LABELS = {
    "significance": "Significance",
    "threshold": "Threshold",
    "fraction": "Fraction",
    "default": "Method default",
}
FIT_LABELS = {
    "recommended": "Recommended",
    "works": "Works",
    "not_useful": "Not useful",
    "not_offered": "Not offered",
}
# Options that the filter sets rather than the method, as (argument, where).
FILTER_OPTIONS = {"mode": "direction"}


def on_page_markdown(markdown: str, page: Any, **_kwargs: Any) -> str:
    uri = page.file.src_uri
    if not uri.startswith("methods/") or not MARKER.search(markdown):
        return markdown
    return method_sections(markdown, uri.removeprefix("methods/").removesuffix(".md"))


def method_sections(markdown: str, name: str) -> str:
    """Replace the guide markers in a method page with generated Markdown."""

    metadata = nb.describe_method(name)
    guide = metadata["guide"]
    sections = {
        "filters": lambda: filters_section(guide),
        "meaning": lambda: meaning_section(name, guide, metadata),
    }
    return MARKER.sub(lambda match: sections[match.group(1)](), markdown)


def filters_section(guide: Mapping[str, Any]) -> str:
    fit_order = list(FIT_LABELS)
    filter_order = list(FILTER_LABELS)
    rows = sorted(
        guide["filters"].items(),
        key=lambda item: (
            fit_order.index(item[1]["fit"]),
            filter_order.index(item[0]),
        ),
    )
    lines = [
        "## Which filters fit",
        "",
        "| Filter | Fit | Why |",
        "| --- | --- | --- |",
    ]
    for filter_name, entry in rows:
        link = f"[{FILTER_LABELS[filter_name]}](../filters/{filter_name}.md)"
        lines.append(f"| {link} | {FIT_LABELS[entry['fit']]} | {_fill(entry['why'])} |")
    return "\n".join(lines) + "\n"


def meaning_section(
    name: str, guide: Mapping[str, Any], metadata: Mapping[str, Any]
) -> str:
    meaning = guide["meaning"]
    options = guide.get("options", {})
    defaults = {key: _default(name, key, metadata) for key in options}
    order = ("nodes", "edges") if metadata["target"] == "node" else ("edges", "nodes")

    bullets: list[str] = []
    for key in order:
        bullets.extend(_meaning_bullets(meaning[key], options, defaults))
    if "groups" in meaning:
        bullets.append(_fill(meaning["groups"]))
    bullets.append(f"Other {DEFAULT_WORDS['nodes']} {_fill(meaning['left_alone'])}.")

    lines = ["## What the backbone means", ""]
    lines.extend(f"- {bullet}" for bullet in bullets)
    if options:
        lines.extend(["", "| Option | Value | What changes |", "| --- | --- | --- |"])
        for key, option in options.items():
            lines.extend(_option_rows(key, option, defaults[key]))
    if guide.get("watch_out"):
        lines.extend(["", "**Watch out**", ""])
        lines.extend(f"- {_fill(text)}" for text in guide["watch_out"])
    lines.extend(
        [
            "",
            "`result.describe()` writes these lines for your own run, in your words "
            "and with your counts and group sizes. See "
            "[Describe a backbone](../python/describe.md).",
        ]
    )
    return "\n".join(lines) + "\n"


def _meaning_bullets(
    template: str, options: Mapping[str, Any], defaults: Mapping[str, object]
) -> list[str]:
    """One sentence, or one per value when an option without a default fills it."""

    used = [
        (key, option)
        for key, option in options.items()
        if "slot" in option and "{" + option["slot"] + "}" in template
    ]
    if not used:
        return [_fill(template)]
    key, option = used[0]
    slot = option["slot"]
    values = option["values"]
    default = defaults[key]
    if default in values:
        text = _fill(template, {slot: values[default]["slot"]})
        return [f"{text[:-1]} (with {_argument(key, default)})."]
    return [
        f"With {_argument(key, value)}, "
        + _lower_first(_fill(template, {slot: entry["slot"]}))
        for value, entry in values.items()
    ]


def _option_rows(key: str, option: Mapping[str, Any], default: object) -> list[str]:
    code = FILTER_OPTIONS.get(key, key)
    where = " in the filter" if key in FILTER_OPTIONS else ""
    label = f"{option['label']} (`{code}`{where})"
    values = option.get("values")
    if not values:
        if default is None:
            value = "Required"
        elif isinstance(default, bool):
            # The text says what switching it on or off does.
            value = f"`{not default!r}` (default `{default!r}`)"
        else:
            value = f"`{default!r}` (default)"
        return [f"| {label} | {value} | {_fill(option['text'])} |"]
    rows = []
    for index, (value, entry) in enumerate(values.items()):
        shown = f"`{value!r}`".replace("'", '"')
        if value == default:
            shown += " (default)"
        rows.append(
            f"| {label if index == 0 else ''} | {shown} | {_fill(entry['text'])} |"
        )
    return rows


def _default(name: str, key: str, metadata: Mapping[str, Any]) -> object:
    if key in FILTER_OPTIONS:
        return None
    if f"default_{key}" in metadata:
        return metadata[f"default_{key}"]
    compute = getattr(registry, f"compute_{name}", None)
    parameter = inspect.signature(compute).parameters.get(key) if compute else None
    if parameter is None or parameter.default is inspect.Parameter.empty:
        return None
    return parameter.default


def _argument(key: str, value: object) -> str:
    return f'`{FILTER_OPTIONS.get(key, key)}="{value}"`'


def _fill(template: str, slots: Mapping[str, str] | None = None) -> str:
    return fill_template(template, DEFAULT_WORDS, slots)


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]
