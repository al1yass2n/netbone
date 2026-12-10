from __future__ import annotations

import contextlib
import io
import re
import runpy
from pathlib import Path
from typing import Any

import pytest

import netbone as nb


def test_readme_links_work_on_pypi() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)]+)\)", readme)

    relative = [t for t in targets if not t.startswith(("http://", "https://", "#"))]
    assert relative == []


def test_readme_documentation_links_exist() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    pages = re.findall(r"\]\(https://al1yass2n\.github\.io/netbone/([^)#]*)\)", readme)

    assert pages
    missing = [
        page
        for page in pages
        if page.strip("/") != "demo"
        and not Path("docs", page.strip("/") + ".md").exists()
        and not Path("docs", page, "index.md").exists()
    ]
    assert missing == []


def test_documentation_internal_links_exist() -> None:
    missing_links: list[str] = []

    for path in sorted(Path("docs").rglob("*.md")):
        content = path.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", content):
            target_path = target.split("#", maxsplit=1)[0]
            if not target_path or _is_external_link(target_path):
                continue

            resolved_path = (path.parent / target_path).resolve()
            if not resolved_path.exists():
                missing_links.append(f"{path}: {target}")

    assert missing_links == []


def test_mkdocs_navigation_paths_exist() -> None:
    config = Path("mkdocs.yml").read_text(encoding="utf-8")
    paths = re.findall(r": ([A-Za-z0-9_./-]+\.md)$", config, flags=re.MULTILINE)

    assert paths
    assert [path for path in paths if not (Path("docs") / path).exists()] == []


def test_registered_methods_have_public_docs() -> None:
    documented_methods = {path.stem for path in Path("docs/methods").glob("*.md")}

    assert set(nb.list_methods()) <= documented_methods


def test_registered_filters_have_public_docs() -> None:
    documented_filters = {path.stem for path in Path("docs/filters").glob("*.md")}

    assert set(nb.list_filters()) <= documented_filters


def test_mkdocs_nav_includes_registered_method_and_filter_docs() -> None:
    nav_text = Path("mkdocs.yml").read_text(encoding="utf-8")

    for method_name in nb.list_methods():
        assert f"methods/{method_name}.md" in nav_text
    for filter_name in nb.list_filters():
        assert f"filters/{filter_name}.md" in nav_text


def test_docs_extra_declares_documentation_tooling() -> None:
    pyproject = _parse_toml(Path("pyproject.toml").read_text(encoding="utf-8"))
    docs_dependencies = pyproject["project"]["optional-dependencies"]["docs"]

    assert any(str(dependency).startswith("mkdocs") for dependency in docs_dependencies)
    assert any(
        str(dependency).startswith("mkdocstrings") for dependency in docs_dependencies
    )
    for hook_dependency in ("pymdown-extensions", "latex2mathml"):
        assert any(
            str(dependency).startswith(hook_dependency)
            for dependency in docs_dependencies
        )


@pytest.mark.parametrize("name", nb.list_methods())
def test_method_page_example_runs_on_the_sample_graph(name: str) -> None:
    catalog = Path("docs/reference/methods.md").read_text(encoding="utf-8")
    setup = catalog.split("## Try a method", 1)[1].split("```python\n", 1)[1]
    page = Path(f"docs/methods/{name}.md").read_text(encoding="utf-8")
    example = page.split("## Run the method", 1)[1].split("```python\n", 1)[1]
    namespace: dict[str, Any] = {}

    exec(setup.split("```", 1)[0], namespace)
    with contextlib.redirect_stdout(io.StringIO()):
        exec(example.split("```", 1)[0], namespace)

    assert namespace["backbone"].method_result.method_name == name


def test_source_distribution_manifest_includes_docs_site_config() -> None:
    manifest = Path("MANIFEST.in").read_text(encoding="utf-8")

    assert "include mkdocs.yml" in manifest
    assert "recursive-include docs_hooks *.py" in manifest
    assert "recursive-include docs/assets/screens *.png" in manifest
    assert "recursive-include web/scripts *.mjs" in manifest


def test_every_web_app_screenshot_is_shown_with_a_description() -> None:
    screens = Path("docs/assets/screens")
    pages = "\n".join(
        path.read_text(encoding="utf-8") for path in Path("docs").rglob("*.md")
    )
    images = re.findall(r"!\[([^\]]*)\]\(\.\./assets/screens/([^)]+)\)", pages)
    shown = {name for _alt, name in images}

    assert shown == {path.name for path in screens.glob("*.png")}
    assert all(len(alt.split()) >= 5 for alt, _name in images)
    script = Path("web/scripts/docs-screenshots.mjs").read_text(encoding="utf-8")
    assert {f"{path.stem}" for path in screens.glob("*.png")} <= set(
        re.findall(r'"([a-z-]+)"\);', script)
    )


def _parse_toml(content: str) -> dict[str, Any]:
    import tomllib

    return tomllib.loads(content)


def _is_external_link(target: str) -> bool:
    return bool(re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target))


@pytest.mark.parametrize("name", nb.list_methods())
def test_method_page_sections_come_from_the_method_guide(name: str) -> None:
    hooks = runpy.run_path("docs_hooks/guides.py")
    page = Path(f"docs/methods/{name}.md").read_text(encoding="utf-8")

    assert page.count("<!-- netbone:filters -->") == 1
    assert page.count("<!-- netbone:meaning -->") == 1
    built = hooks["method_sections"](page, name)
    guide = nb.describe_method(name)["guide"]
    recommended = next(
        filter_name
        for filter_name, entry in guide["filters"].items()
        if entry["fit"] == "recommended"
    )
    label = hooks["FILTER_LABELS"][recommended]
    assert "<!-- netbone:" not in built
    assert f"| [{label}](../filters/{recommended}.md) | Recommended |" in built
    assert "## What the backbone means" in built
    assert "{" not in built.split("## What the backbone means", 1)[1].split("##")[0]


def test_describe_page_examples_run_in_order() -> None:
    page = Path("docs/python/describe.md").read_text(encoding="utf-8")
    namespace: dict[str, Any] = {}

    with contextlib.redirect_stdout(io.StringIO()) as output:
        for block in re.findall(r"```python\n(.*?)```", page, re.S):
            exec(block, namespace)

    printed = output.getvalue()
    assert "Kept: 26 of 254 co-appearances (10%), Disparity at p < 0.05." in printed
    for line in printed.splitlines()[:6]:
        label, text = line.split(": ", 1)
        assert f"- **{label}:** {text.split(' ', 1)[0]}" in page
