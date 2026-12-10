# Metric Distance Backbone

Keeps every edge that is itself a shortest path between its endpoints, so
every shortest-path distance in the network is preserved.
{: .lede }

<dl class="method-facts">
<div><dt>Registered name</dt><dd><code>metric_distance_backbone</code></dd></div>
<div><dt>Scores</dt><dd>Edges</dd></div>
<div><dt>Statistic</dt><dd><code>metric_distance_backbone_selected</code>, higher is stronger</dd></div>
<div><dt>Directed graphs</dt><dd>Supported</dd></div>
<div><dt>Weights</dt><dd>Required, positive</dd></div>
<div><dt>Suggested filter</dt><dd>Selection flag = 1</dd></div>
</dl>

## How it works

Weights become distances \(d(u, v)\), and a path's length is the sum of its
edge distances. Let \(d^*(u, v)\) be the shortest path length from \(u\) to
\(v\), which may be the edge itself. An edge is kept when no other path is
strictly shorter:

$$
d(u, v) \le d^*(u, v)
$$

An edge that ties with a detour is kept. Sums are compared with netbone's
shared relative tolerance of \(10^{-9}\), so a tie that floating-point
rounding makes look slightly shorter, such as \(0.1 + 0.7\) against \(0.8\), still counts as a
tie. Removing the dropped edges leaves every shortest-path distance
unchanged.

Every edge also gets a distortion, the edge's distance divided by the
shortest distance between its endpoints:

$$
s(u, v) = \frac{d(u, v)}{d^*(u, v)}
$$

It is 1 for kept edges and above 1 for the rest. A distortion of 1.2 means a
detour exists that is 1.2 times shorter than the edge. Filter on
`metric_distance_backbone_distortion` with a threshold to keep more than the
backbone, from the backbone at 1 up to the whole graph.

In a directed graph, paths follow edge directions, and \(u \to v\) and
\(v \to u\) are scored separately.

## Parameters

| Parameter | Default | Meaning |
| --- | --- | --- |
| `weight` | `"auto"` | Edge attribute to read. `"auto"` uses `weight` when every edge has it; see [how weights are chosen](../reference/methods.md#how-weights-are-chosen). |
| `distance_transform` | `"inverse"` | `"inverse"` reads larger weights as stronger, closer ties and uses `1 / weight` as path length. `"identity"` reads the weight as a length. |

## Output columns

| Column | Meaning |
| --- | --- |
| `metric_distance_backbone_weight` | The weight read from the graph. |
| `metric_distance_backbone_distance` | The edge's distance after the transform. |
| `metric_distance_backbone_shortest_distance` | The shortest path length between the endpoints, \(d^*\). |
| `metric_distance_backbone_distortion` | The distance divided by the shortest distance, 1 for kept edges. |
| `metric_distance_backbone_selected` | 1 for a kept edge, 0 otherwise. |

Every row also has `edge_id`, `source`, and `target`, plus Netbone's internal
`source_id` and `target_id`.

## Cost

A Dijkstra search from every node that stops once the node's neighbors are
reached, with dropped edges removed before the next search. This is the STLP
algorithm of the original implementation. The worst case is about
\(O(nm + n^2 \log n)\), and sparse graphs finish much sooner.

## Run the method

Use the [sample graph](../reference/methods.md#try-a-method) or substitute a
compatible graph of your own.

```python
pipeline = nb.pipeline().score("metric_distance_backbone", weight="weight")
backbone = pipeline.filter("default").run(graph)
print(backbone.summary())
```

To keep edges up to a distortion of 1.5 instead:

```python
pipeline = nb.pipeline().score("metric_distance_backbone", weight="weight")
backbone = pipeline.filter(
    "threshold",
    statistic="metric_distance_backbone_distortion",
    value=1.5,
    operator="less_equal",
).run(graph)
```

## Credits

The original implementation is Rion Brattig Correia and Felipe Xavier
Costa's [distanceclosure](https://github.com/CASCI-lab/distanceclosure),
which Netbone 0.2.3 built on. Netbone's version is written independently
and follows the same definitions.

## References

<div class="method-references" markdown="1">

- Simas, T., Correia, R. B., & Rocha, L. M. (2021). The distance backbone of complex networks. Journal of Complex Networks, 9(6), cnab021. [doi:10.1093/comnet/cnab021](https://doi.org/10.1093/comnet/cnab021)

<details class="bibtex" markdown="1">
<summary>BibTeX</summary>

```bibtex
@article{simas2021distance,
  author = {Simas, T. and Correia, R. B. and Rocha, L. M.},
  title = {The distance backbone of complex networks},
  journal = {Journal of Complex Networks},
  year = {2021},
  volume = {9},
  number = {6},
  pages = {cnab021},
  doi = {10.1093/comnet/cnab021}
}
```

</details>

- Simas, T., & Rocha, L. M. (2015). Distance closures on complex networks. Network Science, 3(2), 227–268. [doi:10.1017/nws.2015.11](https://doi.org/10.1017/nws.2015.11)

<details class="bibtex" markdown="1">
<summary>BibTeX</summary>

```bibtex
@article{simas2015distance,
  author = {Simas, T. and Rocha, L. M.},
  title = {Distance closures on complex networks},
  journal = {Network Science},
  year = {2015},
  volume = {3},
  number = {2},
  pages = {227--268},
  doi = {10.1017/nws.2015.11}
}
```

</details>

- Costa, F. X., Correia, R. B., & Rocha, L. M. (2023). The distance backbone of directed networks. In Complex Networks and Their Applications XI, Studies in Computational Intelligence 1078, 135–147. Springer. [doi:10.1007/978-3-031-21131-7_11](https://doi.org/10.1007/978-3-031-21131-7_11)

<details class="bibtex" markdown="1">
<summary>BibTeX</summary>

```bibtex
@inproceedings{costa2023distance,
  author = {Costa, F. X. and Correia, R. B. and Rocha, L. M.},
  title = {The distance backbone of directed networks},
  booktitle = {Complex Networks and Their Applications XI},
  series = {Studies in Computational Intelligence},
  volume = {1078},
  year = {2023},
  publisher = {Springer},
  pages = {135--147},
  doi = {10.1007/978-3-031-21131-7_11}
}
```

</details>

</div>
