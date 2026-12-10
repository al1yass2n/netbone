# Prepare network inputs

A `Network` is Netbone's validated representation of a simple graph. Its
internal integer identifiers link graph elements to statistics rows. Use
`network.to_original_graph()` or `result.graph` when you need the original
node labels and input attributes. The input graph stays available as
`result.original_graph`.

## Choose a loader

| Input | Python entry point | How weights and direction are handled |
| --- | --- | --- |
| CSV, TSV, or space-separated edge list | `nb.from_edgelist(path)` | Selected weight column becomes `weight`. Set `weight=None` for files without a weight column, `delimiter="\t"` for TSV, and `delimiter=" "` for columns separated by spaces. |
| GraphML | `nb.from_graphml(path)` | Direction and node and edge attributes come from the file. Pass the chosen numeric attribute to the scoring method. |
| NetworkX | `nb.from_graph(graph)` | A simple `Graph` or `DiGraph` is normalized. Scoring and pipeline execution also accept NetworkX graphs directly. |
| Time-stamped rows | `nb.from_temporal_edgelist(path)` | [Aggregate events into a weighted graph](temporal.md) before running a pipeline. |

By default, static edge lists expect `source`, `target`, and `weight` columns.
Pass their actual names as keyword arguments. Files must be UTF-8 text; in
Excel, save as **CSV UTF-8**. A static file needs one row per edge, and a file
with a header but no rows is rejected. With `directed=False`, reverse rows
belong to the same undirected edge, so a `b,a` row after `a,b` is rejected with
both row numbers and a hint to pass `directed=True`. Merge rows that really
repeat an edge before loading, for example by summing their weights.

Node ids are read as written: a column of plain integers such as `1, 2, 10`
becomes Python ints, and anything else, including `007`, `NA`, or `None`, stays
a string label. Spaces after the delimiter are ignored, and so is a trailing
delimiter at the end of each row. With `delimiter=" "`, any run of spaces or
tabs separates two values, so aligned columns load as they look. Put a label
that contains a space in double quotes, as in `"New York"`. A row with more non-empty values than the
header has columns is rejected with its row number, because its columns would
not line up. Weights must be finite numbers (`true` and `false` are rejected),
and a self-loop row is rejected with its row number. GraphML or a NetworkX
graph can represent isolated nodes explicitly.

## Say what the weights mean

Weights mean different things in different data. In a trade or contact
network, a larger weight is a stronger link. In a road or travel-time network,
a larger weight is a longer, costlier link. Tell Netbone which one you have
when you load the network, and every method reads the weights that way:

```python
roads = nb.from_edgelist("roads.csv", weight="minutes", weight_meaning="distance")
roads.weight_meaning  # "distance"
```

`weight_meaning` is `"strength"` by default, and `from_edgelist`,
`from_graphml`, and `from_graph` all accept it. Aggregated
[temporal networks](temporal.md) are strengths, since their weights add up
activity.

The meaning travels with the network and its results:

- It is in `network.metadata`, in `network.summary()`, and in
  `result.parameters["weight_meaning"]` of every method that read a weight.
- A backbone's configuration, `backbone.pipeline_config`, records it in the
  method parameters. Replaying that configuration on a network that reads the
  weights differently raises an error instead of quietly running on the
  wrong meaning.
- Graphs that leave Netbone, such as `backbone.graph`,
  `network.to_original_graph()`, and GraphML files written from them, carry
  it in the graph attribute `netbone_weight_meaning`. `from_graph` and
  `from_graphml` read it back when you do not pass `weight_meaning`, so
  scoring a backbone again reads its weights the same way.

Methods that follow shortest paths work with both meanings. On a strength
network they use `1 / weight` as the length of a link, and on a distance
network they use the weight itself. These are
[Edge Betweenness](../methods/edge_betweenness.md),
[Node Betweenness](../methods/node_betweenness.md),
[Link Salience](../methods/link_salience.md),
[H-Backbone](../methods/h_backbone.md), [GLANB](../methods/glanb.md),
[Link Prediction](../methods/link_prediction.md),
[Link Prediction Isolation Forest](../methods/link_prediction_iforest.md),
and the [Metric](../methods/metric_distance_backbone.md) and
[Ultrametric](../methods/ultrametric_distance_backbone.md) distance
backbones. Where one of them also needs a strength, such as H-Backbone's
\(h_s\) or the link prediction similarities, it uses `1 / weight` on a
distance network. `nb.describe_method(name)["weight_meanings"]` lists the
meanings a method accepts.

Every other method that reads weights treats them as strengths, so it refuses
distance weights with an error instead of treating long links as strong ones.
Load the network with `weight_meaning="strength"` if the weights really are
strengths, score a network whose weights are strengths, or pass
`allow_distance=True` to run the method on the distances anyway. The result
then carries a warning and records `allow_distance=True` in its parameters.
Passed anywhere else, `allow_distance=True` changes nothing and the result
carries a warning saying so.
Methods whose weights are optional, such as Edge Weight and the Maximum
Spanning Forest, also run without weights with `weight=None`.

To turn strengths into distances yourself, use `nb.to_distance`. It returns a
copy in which the converted attribute is marked as distances, and leaves the
input as it was:

```python
import networkx as nx
import netbone as nb

trade = nx.Graph()
trade.add_weighted_edges_from([("A", "B", 4.0), ("B", "C", 2.0)])
distances = nb.to_distance(trade)  # 1 / weight
assert distances.to_original_graph()["A"]["B"]["weight"] == 0.25
custom = nb.to_distance(trade, method=lambda w: 10 - w)
assert custom.weight_meaning == "distance"
```

A custom conversion receives one weight and must return a positive, finite
distance. Pass `weight="flow"` to convert another edge attribute. Only that
attribute becomes distances: `network.meaning_of("flow")` is `"distance"`,
while `weight` and every other attribute keep their meaning. The conversions
are recorded in `network.metadata["distance_conversions"]`.

## Preserve or project directed links

Use `directed=True` for a CSV containing source-to-target arcs. A directed
file can contain both `A → B` and `B → A`. Check the
[method catalog](../reference/methods.md) for directed support. If orientation
can be discarded for your question, project explicitly and record the merge
rule for reciprocal weights.

```python
import networkx as nx
import netbone as nb

flows = nx.DiGraph()
flows.add_weighted_edges_from([("north", "south", 4), ("south", "north", 3)])
projected = nb.to_undirected(flows)
assert projected.to_original_graph()["north"]["south"]["weight"] == 7
```

The default `weight="auto"` follows the same rule as scoring: weights are
merged when every arc has a `weight`, the projection is unweighted when none
do, and an error names the count when only some do. Choose the merge with
`reciprocal_merge`: `sum` (default), `mean`, `max`, or `min`. The rule
applies to the weights as they are, whatever they mean, and the projection
keeps the network's weight meaning. For distances, `min` keeps the shorter
direction and `mean` the average one. Pass
`weight=None` for an unweighted projection; it removes `weight` from every
edge, so the result is never partially weighted. Other reciprocal attribute
conflicts are recorded as directional provenance.

Parallel edges are unsupported. Most methods reject self-loops, so check
compatibility before scoring data with loops. The
[input API reference](../reference/networks.md) contains the loader signatures.
