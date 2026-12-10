# Develop and publish the documentation

Use a checkout of the source repository from its root. Install the extras
in an active [virtual environment](start/install.md).

```bash
python -m pip install -e ".[dev,docs]"
```

## Preview and build

The documentation includes a static build of the [web demo](browser/sample-demo.md).
From the repository root, build the frontend and generate its fixtures first.
Use the Python environment above and Node.js 24, which is also used in CI.

```bash
npm ci --prefix web
npm run build:demo --prefix web
python examples/build_sample_demo.py docs/demo/data
```

```bash
python -m mkdocs serve --strict
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/). MkDocs reloads changes to the
Markdown and navigation while the server runs. For the same strict build
used in GitHub Actions, run this command.

```bash
python -m mkdocs build --strict
```

The build writes to `site/`. Add pages through `mkdocs.yml` and link to
relative Markdown paths in the source. The Python reference uses
mkdocstrings directives that read signatures and docstrings from `src/`.
Update docstrings when the corresponding public contract changes and run
new examples from an installed environment.

Open the demo from the homepage. Regenerate its files after changing the
dataset, supported settings, web interface, or Python result format.

## Refresh the web app screenshots

The browser guides show screenshots of the web app. A script regenerates
them from the local app and the built demo, so they match the current
interface. Run it after a visible UI change, once the demo is built.

```bash
npm run screenshots --prefix web
```

It writes PNG files to `docs/assets/screens`. Set `NETBONE_PYTHON` to choose
the Python interpreter, and `NETBONE_BROWSER_EXECUTABLE` or
`NETBONE_BROWSER_CHANNEL` to choose the browser Playwright starts. Review the
images before committing them.

## Run project checks

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m build
```

The [examples directory](https://github.com/al1yass2n/netbone/tree/HEAD/examples)
contains runnable workflows for extraction, comparison, sweeps, temporal
aggregation, reporting, experiment bundles, and plotting. From the checkout,
run individual examples with Python, for instance
`python examples/parameter_sweep.py`.

If working on the frontend, CI uses Node.js 24. Use `npm ci --prefix web` to
install frontend dependencies, `npm test --prefix web` to run the frontend unit
tests, and `npm run build --prefix web` to build the packaged assets. Commit the
rebuilt `src/netbone/webapp/static` files with any UI change; CI fails when they
differ from a fresh build.

## Publish the static site

Publishing a GitHub release also publishes the site to GitHub Pages, so the
site always matches the latest release on PyPI. The Documentation workflow
builds the demo and the site from the release tag, and once that build passes,
it runs `mkdocs gh-deploy` to update the `gh-pages` branch. To publish between
releases, for example to fix a typo, open **Actions → Documentation → Run
workflow** on GitHub and pick `main` or a release tag. Use the manual steps
below to publish from a fork or to another host.

From a clean checkout of the revision to publish, follow the demo and site
build steps above and review the generated site.
Deploy the contents of `site/` to a static host or use GitHub Pages. Set
`NETBONE_DOCS_SITE_URL` to the public URL, including any path prefix, before
building for publication. This sets the canonical URL and the links on the
404 page.

For GitHub Pages, ensure the `origin` remote points to the publishing
repository. Run these commands with credentials that can push to its
`gh-pages` branch. Substitute your site's URL when publishing from a fork
or to a custom domain.

```bash
export NETBONE_DOCS_SITE_URL=https://al1yass2n.github.io/netbone/
python -m mkdocs gh-deploy --strict
```

In PowerShell, set the variable with
`$env:NETBONE_DOCS_SITE_URL = "https://al1yass2n.github.io/netbone/"`, then
run the same MkDocs command.

The command builds the site and pushes the generated files to `gh-pages`.
For the first deployment, open **Settings → Pages** in the GitHub repository
after the branch has been pushed. Select **Deploy from a branch** and set
the source to `gh-pages` and `/(root)`. The Documentation workflow builds
the site on every push and pull request as a check, without publishing it.
[GitHub Pages deployment in MkDocs](https://www.mkdocs.org/user-guide/deploying-your-docs/#project-pages)

## Release to PyPI

Releases publish to PyPI from GitHub with
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API
token is stored anywhere.

1. Set the new version in `pyproject.toml` and `src/netbone/_version.py`,
   and date its entry in the [release notes](changelog.md). Merge to `main`.
2. On GitHub, create a release with a tag named after the version, such as
   `v0.3.0`, and publish it.

Publishing the release starts two workflows. The **Publish to PyPI**
workflow checks that the tag matches the version in `pyproject.toml`, runs
the tests, builds the sdist and wheel, checks them with
`twine check --strict`, and uploads them from the `pypi` environment.
A version can be uploaded to PyPI only once. The **Documentation** workflow
rebuilds the site from the same tag and publishes it to GitHub Pages.
