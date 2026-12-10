# Modularity Backbone

Ranks nodes by how much the network's community structure changes without
them. It keeps the nodes that shape the communities.
{: .lede }

<dl class="method-facts">
<div><dt>Registered name</dt><dd><code>modularity_backbone</code></dd></div>
<div><dt>Scores</dt><dd>Nodes</dd></div>
<div><dt>Statistic</dt><dd><code>modularity_backbone_score</code>, higher is stronger</dd></div>
<div><dt>Directed graphs</dt><dd>Not supported</dd></div>
<div><dt>Weights</dt><dd>Optional, positive</dd></div>
<div><dt>Suggested filter</dt><dd>10% fraction</dd></div>
</dl>

## How it works

Louvain finds the communities once. With \(m\) the total edge weight,
\(L_c\) the weight inside community \(c\), and \(D_c\) the total strength
of its nodes, the modularity is

$$
Q = \sum_c \left[ \frac{L_c}{m} - \left( \frac{D_c}{2m} \right)^2 \right]
$$

The vitality of node \(v\) is \(Q - Q_{-v}\), where \(Q_{-v}\) is the
modularity after removing \(v\) and its edges while the other nodes keep their
communities. A positive vitality marks a node that holds its community
together. A negative one marks a node that links communities.

The `vitality` parameter sets how the score treats the sign:

- `"absolute"` (default) scores by the size of the change, so both kinds of
  node rank high. Use it to find every node that shapes the communities.
- `"signed"` keeps the sign. Nodes inside communities rank high and nodes
  between communities rank low. Use it to tell the two kinds apart. Keep the
  top fraction for community cores, or filter for scores below 0 for the
  nodes that link communities.

Louvain is randomized, so `random_state` fixes the communities and makes runs
repeatable. The backbone keeps the links among the selected nodes.

<!-- netbone:filters -->

<!-- netbone:meaning -->

## Parameters

| Parameter | Default | Meaning |
| --- | --- | --- |
| `weight` | `"auto"` | Edge attribute to read. `"auto"` uses `weight` when every edge has it and runs unweighted otherwise; `None` always runs unweighted. See [how weights are chosen](../reference/methods.md#how-weights-are-chosen). |
| `vitality` | `"absolute"` | `"absolute"` scores by the size of the change. `"signed"` keeps its sign. |
| `random_state` | `0` | Seed for the Louvain community search. |

## Output columns

| Column | Meaning |
| --- | --- |
| `modularity_backbone_community` | The node's Louvain community, numbered from 0. |
| `modularity_backbone_vitality` | \(Q - Q_{-v}\), with its sign. |
| `modularity_backbone_score` | The vitality, absolute or signed as `vitality` sets. |

Every row also has `node_id` and the original `node` label. The result's
`metadata` records the full `modularity` and the `community_count`.

## Cost

One Louvain run, then time linear in each node's degree, so about linear in
the number of edges after the community search.

## Run the method

Use the [sample graph](../reference/methods.md#try-a-method) or substitute a
compatible graph of your own.

```python
pipeline = nb.pipeline().score("modularity_backbone")
pipeline = pipeline.filter("fraction", fraction=0.5)
backbone = pipeline.run(graph)
print(backbone.summary())
print(backbone.describe())
```

Keep only the nodes that link communities:

```python
pipeline = nb.pipeline().score("modularity_backbone", vitality="signed")
pipeline = pipeline.filter("threshold", value=0, operator="less")
backbone = pipeline.run(graph)
print(backbone.summary())
```

## References

Rajeh et al. defined the backbone. Magelinski et al. defined modularity
vitality, and Blondel et al. the Louvain method, which Netbone runs through
NetworkX.

<div class="method-references" markdown="1">

- Rajeh, S., Savonnet, M., Leclercq, E., & Cherifi, H. (2022). Modularity-based backbone extraction in weighted complex networks. In Network Science (NetSci-X 2022), Lecture Notes in Computer Science 13197. Springer. [doi:10.1007/978-3-030-97240-0_6](https://doi.org/10.1007/978-3-030-97240-0_6)
- Magelinski, T., Bartulovic, M., & Carley, K. M. (2021). Measuring node contribution to community structure with modularity vitality. IEEE Transactions on Network Science and Engineering, 8(1), 707–723. [doi:10.1109/TNSE.2020.3049068](https://doi.org/10.1109/TNSE.2020.3049068)
- Blondel, V. D., Guillaume, J.-L., Lambiotte, R., & Lefebvre, E. (2008). Fast unfolding of communities in large networks. Journal of Statistical Mechanics: Theory and Experiment, 2008(10), P10008. [doi:10.1088/1742-5468/2008/10/P10008](https://doi.org/10.1088/1742-5468/2008/10/P10008)

<details class="bibtex" markdown="1">
<summary>BibTeX</summary>

```bibtex
@inproceedings{rajeh2022modularitybased,
  author = {Rajeh, S. and Savonnet, M. and Leclercq, E. and Cherifi, H.},
  title = {Modularity-based backbone extraction in weighted complex networks},
  booktitle = {Network Science (NetSci-X 2022)},
  series = {Lecture Notes in Computer Science},
  volume = {13197},
  year = {2022},
  publisher = {Springer},
  doi = {10.1007/978-3-030-97240-0_6}
}

@article{magelinski2021measuring,
  author = {Magelinski, T. and Bartulovic, M. and Carley, K. M.},
  title = {Measuring node contribution to community structure with modularity vitality},
  journal = {IEEE Transactions on Network Science and Engineering},
  year = {2021},
  volume = {8},
  number = {1},
  pages = {707--723},
  doi = {10.1109/TNSE.2020.3049068}
}

@article{blondel2008fast,
  author = {Blondel, V. D. and Guillaume, J.-L. and Lambiotte, R. and Lefebvre, E.},
  title = {Fast unfolding of communities in large networks},
  journal = {Journal of Statistical Mechanics: Theory and Experiment},
  year = {2008},
  volume = {2008},
  number = {10},
  pages = {P10008},
  doi = {10.1088/1742-5468/2008/10/P10008}
}
```

</details>

</div>
