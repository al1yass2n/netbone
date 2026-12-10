# Ultrametric Distance Backbone

Keeps every edge unless its endpoints are already joined by a path whose
longest edge is shorter. It is always contained in the metric distance
backbone.
{: .lede }

<dl class="method-facts">
<div><dt>Registered name</dt><dd><code>ultrametric_distance_backbone</code></dd></div>
<div><dt>Scores</dt><dd>Edges</dd></div>
<div><dt>Statistic</dt><dd><code>ultrametric_distance_backbone_selected</code>, higher is stronger</dd></div>
<div><dt>Directed graphs</dt><dd>Supported</dd></div>
<div><dt>Weights</dt><dd>Required, positive</dd></div>
<div><dt>Suggested filter</dt><dd>Selection flag = 1</dd></div>
</dl>

## How it works

Weights become distances \(d(u, v)\), and a path's length is its largest edge
distance. Let \(d^*(u, v)\) be the smallest such length over all paths from
\(u\) to \(v\), which may be the edge itself. An edge is kept when no other
path is strictly shorter:

$$
d(u, v) \le d^*(u, v)
$$

An edge that ties with a detour is kept, so tied edges can form cycles. In an
undirected graph the result is the union of every minimum spanning forest of
the distances. Netbone's [Maximum Spanning Forest](maximum_spanning_forest.md)
keeps only one of them, breaking ties by edge id. Lengths here are edge
distances, not sums, so they are compared exactly.

Every edge also gets a distortion, the edge's distance divided by
\(d^*(u, v)\). It is 1 for kept edges and above 1 for the rest. Filter on
`ultrametric_distance_backbone_distortion` with a threshold to keep more than
the backbone.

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
| `ultrametric_distance_backbone_weight` | The weight read from the graph. |
| `ultrametric_distance_backbone_distance` | The edge's distance after the transform. |
| `ultrametric_distance_backbone_shortest_distance` | The smallest largest-edge distance between the endpoints, \(d^*\). |
| `ultrametric_distance_backbone_distortion` | The distance divided by \(d^*\), 1 for kept edges. |
| `ultrametric_distance_backbone_selected` | 1 for a kept edge, 0 otherwise. |

Every row also has `edge_id`, `source`, and `target`, plus Netbone's internal
`source_id` and `target_id`.

## Cost

Undirected graphs use a union-find pass over the edges sorted by distance,
checking each group of equal distances before merging it: about
\(O(m \log m)\). It gives the same result as a search from every node.
Directed graphs use the STLP search of the original implementation, a
Dijkstra search from every node that takes the largest edge instead of the
sum: about \(O(nm + n^2 \log n)\) in the worst case.

## Run the method

Use the [sample graph](../reference/methods.md#try-a-method) or substitute a
compatible graph of your own.

```python
pipeline = nb.pipeline().score("ultrametric_distance_backbone", weight="weight")
backbone = pipeline.filter("default").run(graph)
print(backbone.summary())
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
