# Describe a backbone

`result.describe()` says in plain words what a backbone keeps: how much was
kept, what the kept edges and nodes mean for the method and options you chose,
which groups they form, and up to two notes from your data that explain the
result. Fixed templates write every sentence, so the same result always gives
the same words.

## Describe a result in your own words

Pass what your nodes, edges and weight are, in the plural. Without them the
description says nodes, edges and weight.

```python
import networkx as nx
import netbone as nb

graph = nx.les_miserables_graph()
pipeline = nb.pipeline().score("disparity").filter("significance", alpha=0.05)
backbone = pipeline.run(graph)
description = backbone.describe(
    nodes="characters", edges="co-appearances", weight="shared chapters"
)
print(description)
```

It prints one line per label:

- **Kept:** 26 of 254 co-appearances (10%), Disparity at p < 0.05.
- **Edges:** Kept co-appearances carry an unusually large share of the shared
  chapters of at least one of their two characters.
- **Nodes:** 31 of 77 characters keep at least one of their co-appearances. The
  other 46 have no co-appearances that stand out, usually because they split
  their shared chapters evenly.
- **Groups:** The kept co-appearances form 6 groups of 14, 9, 2, 2, 2 and 2
  characters. The largest centers on Valjean, the next on Myriel.
- **Note:** 17 of the 26 kept co-appearances join characters that have no other
  co-appearances. The leaf policy keeps them without a test.
- **Note:** No correction was used. With Holm, 17 co-appearances remain.

The first note shows why the description matters here: two thirds of this
backbone comes from the leaf policy, not from evidence in the weights. With
`leaf_policy="ignore"` the same filter keeps 9 co-appearances in 2 groups.

## What each line says

| Line | What it says |
| --- | --- |
| Kept | How many edges, or nodes for a node method, were kept out of how many, by which method and filter. |
| Edges | What a kept edge means, with your options filled in. |
| Nodes | How many nodes keep at least one edge, and why the others are left alone. A node method says what a kept node means first. |
| Groups | How many groups (connected components) the kept edges form, their sizes, and the busiest node of the largest ones. |
| Note | At most two facts from the data that explain the result, such as edges kept by the leaf policy, ties at a fraction cutoff, or what a Holm correction would keep. |

Each method page has the full wording in
[What the backbone means](../methods/disparity.md#what-the-backbone-means),
with the options that change it.

## Use the parts

```python
description.text("Groups")  # one line, or None
description.notes  # the notes only
description.component_sizes  # (14, 9, 2, 2, 2, 2)
description.to_markdown()  # a Markdown list
description.to_dict()  # JSON-compatible
```

`result.summary()` also reports `component_sizes`: the sizes of the groups with
more than one node, largest first. Nodes left without an edge are not groups.

## In reports and saved experiments

`nb.report(result)` has the description in its own section, and
`nb.save_experiment(result, path)` also writes it to `description.md`. Both
take the same `nodes`, `edges` and `weight` words.

```python
words = {
    "nodes": "characters",
    "edges": "co-appearances",
    "weight": "shared chapters",
}
print(nb.report(backbone, **words).to_markdown())
```

## Read a method's guide

The descriptions come from one guide per method, which the web app and these
docs also use. `nb.describe_method(name)["guide"]` returns it: a one-line
summary, how the score is computed, which filters fit and why, what the kept
items mean, the options that change it, and what to watch out for. Its texts
use `{nodes}`, `{edges}` and `{weight}` for your words.

```python
guide = nb.describe_method("disparity")["guide"]
guide["filters"]["significance"]["fit"]  # "recommended"
```
