# Netbone

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB)](https://al1yass2n.github.io/netbone/start/install/)
[![Total PyPI downloads](https://api.pepy.tech/personalized-badge/netbone?period=TOTAL&units=NONE&left_text=Total%20PyPI%20downloads&left_color=grey&right_color=blue)](https://pepy.tech/projects/netbone)
[![MIT license](https://img.shields.io/badge/license-MIT-green)](https://github.com/al1yass2n/netbone/blob/main/LICENSE)

Extract, compare, and export network backbones with Python or a local web app.

[**Try the web demo**](https://al1yass2n.github.io/netbone/demo/) · [Documentation](https://al1yass2n.github.io/netbone/)

## Use the web app

Install Netbone from PyPI and launch the app.

```bash
python -m pip install netbone
python -m netbone.webapp
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Pick a built-in example or
open your own network, choose a method and filter, then inspect the backbone.
See the [browser guide](https://al1yass2n.github.io/netbone/browser/first-session/) for a walkthrough.

## Use Python

With the same install, extract the strongest 25% of links in the
Karate Club network and print a summary.

```python
import networkx as nx
import netbone as nb

backbone = (
    nb.pipeline()
    .score("edge_weight", weight="weight")
    .filter("fraction", fraction=0.25, tie_policy="exact_stable")
    .run(nx.karate_club_graph())
)
print(backbone.summary())
```

## Earlier versions

Netbone 0.3.0 is a new codebase, and code written for 0.2.x needs to be
ported. The 0.2.x releases came from the
[earlier GitLab project](https://gitlab.liris.cnrs.fr/coregraphie/netbone),
and you can still install them with `python -m pip install "netbone<0.3"`.

## Credits

Netbone implements each method from its published papers, which every method
page cites. Five methods also have well-known original implementations that
earlier Netbone versions built on, and we thank their authors:

- Marginal Likelihood: Navid Dianati's
  [GraphPruning](https://github.com/naviddianati/GraphPruning).
- Doubly Stochastic: Michele Coscia's
  [backboning code](https://www.michelecoscia.com/?page_id=287).
- ECM: deklanw's [maxent_graph](https://github.com/deklanw/maxent_graph).
- Metric and Ultrametric Distance Backbones: Rion Brattig Correia and Felipe
  Xavier Costa's [distanceclosure](https://github.com/CASCI-lab/distanceclosure).

The web app bundles React, React DOM, Scheduler, and Lucide icons. Their
license texts ship with the package in
[`THIRD_PARTY_LICENSES.txt`](https://github.com/al1yass2n/netbone/blob/main/web/public/THIRD_PARTY_LICENSES.txt).

## Citation and license

If you use Netbone in published work, cite Yassin, A., Haidar, A.,
Cherifi, H., Seba, H., & Togni, O. (2023), *An evaluation tool for
backbone extraction techniques in weighted complex networks*.
[Journal article](https://doi.org/10.1038/s41598-023-42076-3)

Netbone is distributed under the [MIT License](https://github.com/al1yass2n/netbone/blob/main/LICENSE).
