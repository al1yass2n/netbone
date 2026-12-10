# Enhanced Configuration Model

Tests whether an edge's weight is larger than expected in a random network
that keeps every node's degree and strength.
{: .lede }

<dl class="method-facts">
<div><dt>Registered name</dt><dd><code>ecm</code></dd></div>
<div><dt>Scores</dt><dd>Edges</dd></div>
<div><dt>Statistic</dt><dd><code>ecm_pvalue</code>, lower is stronger</dd></div>
<div><dt>Directed graphs</dt><dd>Not supported</dd></div>
<div><dt>Weights</dt><dd>Required, positive whole numbers</dd></div>
<div><dt>Suggested filter</dt><dd>Significance</dd></div>
</dl>

## How it works

The enhanced configuration model is the maximum-entropy random network whose
expected degrees \(k_i\) and strengths \(s_i\) match the observed ones. Each
node gets two parameters, \(x_i > 0\) and \(0 < y_i < 1\). A pair is linked
with probability

$$
p_{ij} = \frac{x_i x_j y_i y_j}{1 - y_i y_j + x_i x_j y_i y_j}
$$

and, once linked, its weight follows a geometric law. The p-value of an edge
with weight \(w_{ij}\) is the chance of a weight at least as large:

$$
p = \Pr\left[W_{ij} \geq w_{ij}\right] = p_{ij} \left(y_i y_j\right)^{w_{ij} - 1}
$$

Because degrees are kept as well as strengths, a strong node's edges are not
favored just for being strong. Netbone fits the parameters by maximum
likelihood with Newton's method. If the fit stops before reaching
`tolerance`, the result carries a warning and `metadata["converged"]` is
`False`.

Floating-point values that hold whole counts are accepted. Use a
continuous-weight method when the values are rates or averages.

<!-- netbone:filters -->

<!-- netbone:meaning -->

## Parameters

| Parameter | Default | Meaning |
| --- | --- | --- |
| `weight` | `"auto"` | Edge attribute to read. `"auto"` uses `weight` when every edge has it; see [how weights are chosen](../reference/methods.md#how-weights-are-chosen). |
| `tolerance` | `1e-8` | Largest relative gap allowed between observed and expected degrees and strengths. |
| `max_iterations` | `200` | Most Newton steps before the fit stops. |

## Output columns

| Column | Meaning |
| --- | --- |
| `ecm_weight` | The count read from the graph. |
| `ecm_probability` | The model's link probability \(p_{ij}\). |
| `ecm_pvalue` | The p-value. |

Every row also has `edge_id`, `source`, and `target`, plus Netbone's internal
`source_id` and `target_id`. The result's `metadata` records `converged`,
`iterations`, and the final `relative_error`.

## Cost

Each Newton step solves a dense system with two unknowns per node, so memory
grows with the square of the node count and time with its cube. A network of
1,000 nodes takes about a second.

## Run the method

Use the [sample graph](../reference/methods.md#try-a-method) or substitute a
compatible graph of your own.

```python
pipeline = nb.pipeline().score("ecm", weight="weight")
backbone = pipeline.filter("fraction", fraction=0.5).run(graph)
print(backbone.summary())
print(backbone.describe())
```

## References

Gemmetto et al. defined the filter. Mastrandrea et al. defined the null
model.

<div class="method-references" markdown="1">

- Gemmetto, V., Cardillo, A., & Garlaschelli, D. (2017). Irreducible network backbones: Unbiased graph filtering via maximum entropy. arXiv preprint arXiv:1706.00230. [doi:10.48550/arXiv.1706.00230](https://doi.org/10.48550/arXiv.1706.00230)
- Mastrandrea, R., Squartini, T., Fagiolo, G., & Garlaschelli, D. (2014). Enhanced reconstruction of weighted networks from strengths and degrees. New Journal of Physics, 16(4), 043022. [doi:10.1088/1367-2630/16/4/043022](https://doi.org/10.1088/1367-2630/16/4/043022)

<details class="bibtex" markdown="1">
<summary>BibTeX</summary>

```bibtex
@article{gemmetto2017irreducible,
  author = {Gemmetto, V. and Cardillo, A. and Garlaschelli, D.},
  title = {Irreducible network backbones: Unbiased graph filtering via maximum entropy},
  journal = {arXiv preprint arXiv:1706.00230},
  year = {2017},
  doi = {10.48550/arXiv.1706.00230}
}

@article{mastrandrea2014enhanced,
  author = {Mastrandrea, R. and Squartini, T. and Fagiolo, G. and Garlaschelli, D.},
  title = {Enhanced reconstruction of weighted networks from strengths and degrees},
  journal = {New Journal of Physics},
  year = {2014},
  volume = {16},
  number = {4},
  pages = {043022},
  doi = {10.1088/1367-2630/16/4/043022}
}
```

</details>

</div>
