# Release notes

## Unreleased

### Breaking changes

- The `distance_transform` parameter is gone. What the weights mean is now set
  once, when the network is loaded, with `weight_meaning="strength"` (the
  default) or `weight_meaning="distance"`. Every method reads it from the
  network, so the methods can no longer disagree about the same weights.
  Passing `distance_transform` raises an error that says what to use instead.
  Results pinned to 0.3.0 stay reproducible with
  `python -m pip install "netbone==0.3.0"`.

  | 0.3.0 | Now |
  | --- | --- |
  | `nb.score(net, "link_salience")` | Unchanged: strengths are the default. |
  | `nb.score(net, "link_salience", distance_transform="inverse")` | `nb.score(net, "link_salience")` |
  | `nb.score(net, "link_salience", distance_transform="identity")` | Load with `nb.from_edgelist(path, weight_meaning="distance")`, then `nb.score(net, "link_salience")` |

  See [what the weights mean](python/inputs.md#say-what-the-weights-mean).
- Results record the meaning instead: `result.parameters` has
  `weight_meaning` for every method that read a weight, and no longer has
  `distance_transform`. A backbone's `pipeline_config`, and the web app's
  Settings (JSON), record it too, and replaying them on a network that reads
  the weights differently raises an error.
- Graphs exported from a network, such as `backbone.graph`, carry the meaning
  in the graph attribute `netbone_weight_meaning`, and `from_graph` and
  `from_graphml` read it back.
- [H-Backbone](methods/h_backbone.md) on distance weights now takes its
  strength cutoff over `1 / weight`, reported in a new `h_backbone_strength`
  column. With `distance_transform="identity"` it used the distances as
  strengths, so the longest links counted as the strongest.
- [GLANB](methods/glanb.md) follows the weight meaning too. It used to read
  weights as strengths only.
- Methods that read weights only as strengths, such as the
  [Disparity Filter](methods/disparity.md), refuse weights marked as
  distances. Pass `allow_distance=True` to run them anyway. Passed where it
  changes nothing, it adds a warning that says so. In the web app
  these methods are unavailable when the weights are distances, and temporal
  input is always read as strengths.

### Added

- `nb.to_distance(network)` turns strengths into distances, with `1 / weight`
  or a function of your own. Only the converted attribute, `weight` unless
  you name another, is marked as distances.

- [Modularity Backbone](methods/modularity_backbone.md)
  (`modularity_backbone`) ranks nodes by how much modularity changes when
  they are removed. The default `vitality="absolute"` ranks every node that
  shapes the communities. `vitality="signed"` keeps the sign, so nodes inside
  communities rank high and nodes that link communities rank low.
- [Enhanced Configuration Model](methods/ecm.md) (`ecm`) tests each edge
  weight against a random network that keeps every node's degree and
  strength. It needs whole-number weights and reports p-values.
- Both methods were in 0.2.3 and are now rewritten for the pipeline API. Both
  are in the web app, with method pages in the docs.
- [Metric Distance Backbone](methods/metric_distance_backbone.md)
  (`metric_distance_backbone`) and
  [Ultrametric Distance Backbone](methods/ultrametric_distance_backbone.md)
  (`ultrametric_distance_backbone`) keep every edge that no other path beats.
  A path's length is the sum of its edge distances (metric) or its largest
  edge distance (ultrametric). Both were in 0.2.3 and are rewritten without
  the copy of distanceclosure that 0.2.3 shipped. They now support directed
  graphs and report each edge's distortion, which can be filtered with a
  threshold to keep more than the backbone. Ties are kept, including metric
  ties hidden by floating-point rounding.

### Changed

- NumPy is now a declared dependency. It was already installed with pandas.
- Every method and filter now uses one tie tolerance: two computed values tie
  when they differ by less than one part in a billion. Results no longer
  depend on rounding in the last digit or on the size of the weights.
- [Edge Betweenness](methods/edge_betweenness.md),
  [Node Betweenness](methods/node_betweenness.md) and
  [H-Backbone](methods/h_backbone.md) now count every tied shortest path.
  Before, a path whose length was equal on paper but differed in the last
  digit was dropped, so weighted scores could be off. Scores on weighted
  graphs can change; unweighted graphs are unaffected.
- [Link Salience](methods/link_salience.md) and [GLANB](methods/glanb.md) no
  longer treat paths as tied when the weights are very large. With weights
  around a trillion, every edge used to look salient.
- The [Fraction filter](filters/fraction.md) treats scores that differ only by
  rounding as tied at the cutoff.
- In the web app, nodes that a filter leaves out are drawn as small gray rings
  under the backbone. Before, they were white: nearly invisible in light mode,
  brighter than the kept nodes in dark mode, and able to cover backbone edges.
- The web app's pages use fewer boxes, the sweep chart fits the window, and
  charts no longer repeat the title that the menu above them already shows.
  Downloaded figures keep their title.
- Network settings show which file column fills each role, such as Source and
  Weight, in one clear strip.
- In the web app, all three examples are on screen when their menu opens, the
  numbers on every heatmap shade are readable, and the score alignment chart
  keeps its size on phones, where a swipe over it now scrolls the page.
- The sweep results show one table at a time: the Table view hides the
  Measurements table that repeated it.
- A chosen method shows its paper by author and year, such as Serrano et al.
  2009, right under its name.

## 0.3.0 (2026-12-03)

Netbone 0.3.0 is a rewrite. It replaces the
[0.2.3 PyPI release](https://pypi.org/project/netbone/0.2.3/), which came
from the earlier
[GitLab project](https://gitlab.liris.cnrs.fr/coregraphie/netbone). The
package name and import are still `netbone`, but the API is new, so code
written for 0.2.3 needs to be ported. To keep using 0.2.3, install
`python -m pip install "netbone<0.3"`.

### What's new compared with 0.2.3

- A pipeline API that scores a network, filters the scores, and returns a
  backbone with its tables and a summary. See
  [Extract your first backbone](start/first-backbone.md).
- 20 scoring methods, each with a page that explains how it works and cites
  its source papers where one exists. Eight support directed graphs, and every
  method that can read weights picks weighted or unweighted scoring from the
  graph. See the [method catalog](reference/methods.md).
- Threshold, fraction, significance, and method-default
  [filters](filters/threshold.md), with explicit tie policies. The
  significance filter offers Bonferroni, Holm, and Benjamini-Hochberg
  corrections.
- [Comparison](python/compare.md) metrics, [parameter sweeps](python/sweep.md),
  and [saved experiments and reports](python/reproduce.md).
- [Temporal aggregation](python/temporal.md) of time-stamped interactions.
- Readers for edge lists, GraphML files, and temporal event lists, with
  checks that name the row of any bad input.
- A [local web app](browser/launch.md) that ships with the package and runs
  the same analysis engine. Start it with `python -m netbone.webapp` or
  `netbone-web`.

### Requirements

- Python 3.11 or later. 0.2.3 supported Python 3.10.
- The only required dependencies are NetworkX 3.0 or later and pandas 2.0 or
  later. 0.2.3 pinned exact versions of 20 packages, including igraph, JAX,
  SciPy, statsmodels, Matplotlib, and seaborn.
- Plotting is optional: install `netbone[viz]` for Matplotlib. Link
  Prediction Isolation Forest needs `netbone[ml]` for scikit-learn.

### Porting from 0.2.3

In 0.2.3, each method was a function that you passed to a filter function:

```python
import networkx as nx
import netbone as nb
from netbone.filters import boolean_filter, threshold_filter, fraction_filter

g = nx.les_miserables_graph()
b = nb.high_salience_skeleton(g)
backbone1 = boolean_filter(b)
backbone2 = threshold_filter(b, 0.7)
backbone3 = fraction_filter(b, 0.15)
```

In 0.3.0, you name the method and the filter in a pipeline:

```python
import networkx as nx
import netbone as nb

g = nx.les_miserables_graph()
backbone1 = nb.pipeline().score("link_salience").filter("default").run(g)
backbone2 = (
    nb.pipeline()
    .score("link_salience")
    .filter("threshold", value=0.7, operator="greater_equal")
    .run(g)
)
backbone3 = (
    nb.pipeline().score("link_salience").filter("fraction", fraction=0.15).run(g)
)
```

**Methods**

| 0.2.3 function | 0.3.0 method name |
| --- | --- |
| `disparity` | `disparity` |
| `doubly_stochastic` | `doubly_stochastic` |
| `glanb` | `glanb` |
| `gspar` | `gspar` |
| `h_backbone` | `h_backbone` |
| `lans` | `lans` |
| `marginal_likelihood` | `marginal_likelihood` |
| `noise_corrected` | `noise_corrected` |
| `high_salience_skeleton` | `link_salience` |
| `global_threshold` | `edge_weight` |
| `maximum_spanning_tree` | `maximum_spanning_forest` |
| `pmfg` | `planar_maximally_filtered_graph` |
| `plam` | `primary_linkage` |
| `mlam` | `multiple_linkage` |
| `degree` | `node_degree`, or `node_strength` for `weighted=True` |
| `betweenness` | `edge_betweenness` |

New in 0.3.0: `link_prediction`, `link_prediction_iforest`, and
`node_betweenness`.

Not carried over: `ecm`, `metric_distance_backbone`,
`ultrametric_distance_backbone`, and `modularity_backbone`. Use 0.2.3 if you
need them.

Every method was reimplemented, and defaults such as weight handling and tie
policies are now explicit. Check your results against 0.2.3 when you port,
even for methods that kept their name.

**Filters and other modules**

| 0.2.3 | 0.3.0 |
| --- | --- |
| `boolean_filter(b)` | `.filter("default")` |
| `threshold_filter(b, value)` | `.filter("threshold", value=..., operator=...)` |
| `fraction_filter(b, value)` | `.filter("fraction", fraction=...)` |
| `netbone.compare.Compare` | [`nb.compare`](python/compare.md) and [`nb.sweep`](python/sweep.md) |
| `netbone.measures` | Comparison metrics, listed by `nb.list_metrics()` |
| `netbone.visualize` | `netbone.viz`, which plots comparison and sweep results |

See [Troubleshooting](help.md) for error messages and what to do about each.
