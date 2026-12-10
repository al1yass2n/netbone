# Install Netbone

Use Python 3.11 or later. The distribution and import are both named
`netbone`. The core dependencies are NetworkX, NumPy, and pandas.

## Install from PyPI

Create a virtual environment first.

```bash
python -m venv .venv
```

Activate the environment for your shell.

| Shell | Activation command |
| --- | --- |
| PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Bash or Zsh | `source .venv/bin/activate` |
| Command Prompt | `.venv\Scripts\activate.bat` |

```bash
python -m pip install netbone
python -c "import netbone; print(netbone.__version__)"
```

You should see `0.3.0` or later. The browser app is included in this
install. Start it with `python -m netbone.webapp`, which works whether or not
Python's scripts folder is on your `PATH`.

!!! note "Coming from 0.2.x"
    Netbone 0.3.0 is a new codebase, so code written for 0.2.x needs to be
    ported. The 0.2.x releases came from the
    [earlier GitLab project](https://gitlab.liris.cnrs.fr/coregraphie/netbone).
    To keep using them, install `python -m pip install "netbone<0.3"`.

## Install from source

To work on Netbone itself, clone the
[GitHub repository](https://github.com/al1yass2n/netbone) and run
`python -m pip install .` from its root in an activated environment. See the
[development guide](../develop.md) for the full setup.

## Optional tools

Install the extra you need. From a source checkout, use `".[viz]"` in place
of `"netbone[viz]"`. The `dev` and `docs` extras are for working in a
checkout.

| Extra | Install command | Provides |
| --- | --- | --- |
| `viz` | `python -m pip install "netbone[viz]"` | Matplotlib plotting helpers |
| `ml` | `python -m pip install "netbone[ml]"` | scikit-learn for Link Prediction Isolation Forest |
| `dev` | `python -m pip install -e ".[dev]"` | Development and validation tools |
| `docs` | `python -m pip install -e ".[docs]"` | The documentation builder and Python API handler |

Continue with [your first Python backbone](first-backbone.md) or
[launch the browser app](../browser/launch.md).
