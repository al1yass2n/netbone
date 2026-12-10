# Implements the Enhanced Configuration Model filter of Gemmetto, Cardillo, and
# Garlaschelli (2017). The null model is the enhanced configuration model of
# Mastrandrea, Squartini, Fagiolo, and Garlaschelli (2014). Earlier Netbone
# versions used deklanw's maxent_graph (https://github.com/deklanw/maxent_graph).
"""Enhanced Configuration Model statistical backbone scoring method."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from netbone.exceptions import ConfigurationError
from netbone.methods._references import reference_metadata
from netbone.methods._utils import integer_edge_weights
from netbone.network import EDGE_ID_ATTR, Network
from netbone.results import MethodResult

FloatArray = npt.NDArray[np.float64]

ECM_METADATA: dict[str, object] = {
    "name": "ecm",
    "display_name": "Enhanced Configuration Model",
    "target": "edge",
    "output_type": "pvalue",
    "primary_statistic": "ecm_pvalue",
    "preferred_direction": "lower",
    "supports_directed": False,
    "supports_weighted": True,
    "requires_weights": True,
    "weight_mode": "required",
    "requires_positive_weights": True,
    "requires_integer_weights": True,
    "supports_multigraph": False,
    "supports_self_loops": False,
    "default_filter": "significance",
    "default_weight": "auto",
    "default_tolerance": 1e-8,
    "default_max_iterations": 200,
    **reference_metadata("ecm"),
}

_ARMIJO = 1e-4
_MAX_HALVINGS = 60


def compute_ecm(
    network: Network,
    *,
    weight: str = "weight",
    tolerance: float = 1e-8,
    max_iterations: int = 200,
) -> MethodResult:
    """Compute enhanced-configuration-model p-values for each edge.

    The model keeps every node's degree and strength on average. It is fitted
    by maximum likelihood with Newton's method. An edge's p-value is the
    probability that the model gives the pair a weight at least as large as
    the observed one.

    Args:
        network: Normalized simple undirected network to score.
        weight: Edge attribute with positive whole-number counts.
        tolerance: Largest relative gap allowed between each node's observed
            degree and strength and the model's expected values.
        max_iterations: Most Newton steps to take before stopping.

    Raises:
        ConfigurationError: If `tolerance` or `max_iterations` is not positive.
        ValidationError: If a configured weight is missing or is not a positive
            whole number.
    """

    if not tolerance > 0.0 or not math.isfinite(tolerance):
        raise ConfigurationError("ecm parameter 'tolerance' must be positive.")
    if max_iterations < 1:
        raise ConfigurationError("ecm parameter 'max_iterations' must be positive.")
    weights = integer_edge_weights(network, weight=weight, method_name="ecm")

    graph = network.graph
    active = sorted(node_id for node_id in graph.nodes if graph[node_id])
    position = {node_id: index for index, node_id in enumerate(active)}
    edges = sorted(
        network.graph.edges(data=True),
        key=lambda edge: edge[2][EDGE_ID_ATTR],
    )
    rows_index = np.array([position[source] for source, _, _ in edges], dtype=int)
    cols_index = np.array([position[target] for _, target, _ in edges], dtype=int)
    observed = np.array(
        [weights[int(attributes[EDGE_ID_ATTR])] for _, _, attributes in edges],
        dtype=float,
    )
    degrees = np.zeros(len(active))
    strengths = np.zeros(len(active))
    np.add.at(degrees, rows_index, 1.0)
    np.add.at(degrees, cols_index, 1.0)
    np.add.at(strengths, rows_index, observed)
    np.add.at(strengths, cols_index, observed)

    fit = _fit(degrees, strengths, tolerance=tolerance, max_iterations=max_iterations)
    warnings: tuple[str, ...] = ()
    if not fit.converged:
        warnings = (
            f"ecm stopped after {fit.iterations} iterations with a relative error "
            f"of {fit.error:.2e}, above the tolerance of {tolerance:.0e}. The "
            "p-values are approximate; raise max_iterations or tolerance.",
        )

    pair_alpha = fit.alpha[rows_index] + fit.alpha[cols_index]
    pair_beta = fit.beta[rows_index] + fit.beta[cols_index]
    log_probability = -np.logaddexp(0.0, -_link_logit(pair_alpha, pair_beta))
    probability = np.exp(log_probability)
    pvalues = np.exp(log_probability - (observed - 1.0) * pair_beta)

    rows: list[dict[str, Any]] = []
    for index, (source_id, target_id, attributes) in enumerate(edges):
        rows.append(
            {
                "edge_id": int(attributes[EDGE_ID_ATTR]),
                "source_id": source_id,
                "target_id": target_id,
                "source": network.node_id_to_original[source_id],
                "target": network.node_id_to_original[target_id],
                "ecm_weight": int(observed[index]),
                "ecm_probability": float(probability[index]),
                "ecm_pvalue": float(min(1.0, pvalues[index])),
            }
        )

    statistics = pd.DataFrame(
        rows,
        columns=[
            "edge_id",
            "source_id",
            "target_id",
            "source",
            "target",
            "ecm_weight",
            "ecm_probability",
            "ecm_pvalue",
        ],
    )
    return MethodResult(
        method_name="ecm",
        target="edge",
        statistics=statistics,
        primary_statistic="ecm_pvalue",
        output_type="pvalue",
        preferred_direction="lower",
        parameters={
            "weight": weight,
            "tolerance": tolerance,
            "max_iterations": max_iterations,
        },
        metadata={
            **ECM_METADATA,
            "converged": fit.converged,
            "iterations": fit.iterations,
            "relative_error": fit.error,
        },
        warnings=warnings,
    )


class _Fit:
    def __init__(
        self,
        alpha: FloatArray,
        beta: FloatArray,
        *,
        converged: bool,
        iterations: int,
        error: float,
    ) -> None:
        self.alpha = alpha
        self.beta = beta
        self.converged = converged
        self.iterations = iterations
        self.error = error


def _fit(
    degrees: FloatArray,
    strengths: FloatArray,
    *,
    tolerance: float,
    max_iterations: int,
) -> _Fit:
    """Fit the model in log form, with x = exp(-alpha) and y = exp(-beta).

    The negative log-likelihood is convex in (alpha, beta), so Newton steps
    with a backtracking line search reach the optimum. Its Hessian is the
    covariance of the degrees and strengths under the model.
    """

    count = len(degrees)
    if count == 0:
        empty = np.zeros(0)
        return _Fit(empty, empty, converged=True, iterations=0, error=0.0)

    links = degrees.sum() / 2.0
    x_guess = degrees / math.sqrt(2.0 * links)
    y_guess = np.sqrt(np.clip(1.0 - degrees / strengths, 0.1, 0.9))
    alpha = -np.log(x_guess)
    beta = -np.log(y_guess)
    observed = np.concatenate([degrees, strengths])
    scale = 1.0 + observed

    value, gradient, terms = _evaluate(alpha, beta, degrees, strengths)
    error = float(np.max(np.abs(gradient) / scale))
    iterations = 0
    while error > tolerance and iterations < max_iterations:
        iterations += 1
        hessian = _hessian(terms)
        ridge = 1e-12 * max(1.0, float(np.max(np.diag(hessian))))
        try:
            step = np.linalg.solve(hessian + ridge * np.eye(2 * count), -gradient)
        except np.linalg.LinAlgError:
            step = -gradient
        slope = float(gradient @ step)
        if not slope < 0.0:
            step = -gradient
            slope = float(gradient @ step)

        size = 1.0
        for _ in range(_MAX_HALVINGS):
            trial_alpha = alpha + size * step[:count]
            trial_beta = beta + size * step[count:]
            if _feasible(trial_beta):
                trial = _evaluate(trial_alpha, trial_beta, degrees, strengths)
                if trial[0] <= value + _ARMIJO * size * slope:
                    break
            size /= 2.0
        else:
            break
        alpha, beta = trial_alpha, trial_beta
        value, gradient, terms = trial
        error = float(np.max(np.abs(gradient) / scale))

    return _Fit(
        alpha,
        beta,
        converged=error <= tolerance,
        iterations=iterations,
        error=error,
    )


def _feasible(beta: FloatArray) -> bool:
    if len(beta) < 2:
        return True
    smallest = np.partition(beta, 1)[:2]
    return bool(smallest.sum() > 0.0)


def _link_logit(pair_alpha: FloatArray, pair_beta: FloatArray) -> FloatArray:
    # log(p / (1 - p)) with p = x_i x_j y_i y_j / (1 - y_i y_j + x_i x_j y_i y_j).
    result: FloatArray = -pair_alpha - pair_beta - np.log(-np.expm1(-pair_beta))
    return result


def _evaluate(
    alpha: FloatArray,
    beta: FloatArray,
    degrees: FloatArray,
    strengths: FloatArray,
) -> tuple[float, FloatArray, tuple[FloatArray, FloatArray, FloatArray]]:
    """Return the negative log-likelihood, its gradient, and pair moments."""

    count = len(alpha)
    pair_alpha = alpha[:, None] + alpha[None, :]
    pair_beta = beta[:, None] + beta[None, :]
    off_diagonal = ~np.eye(count, dtype=bool)
    pair_beta = np.where(off_diagonal, pair_beta, 1.0)
    logit = _link_logit(pair_alpha, pair_beta)
    softplus = np.logaddexp(0.0, logit)
    probability = np.where(off_diagonal, np.exp(logit - softplus), 0.0)
    q = np.exp(-pair_beta)
    one_minus_q = -np.expm1(-pair_beta)
    mean_weight = probability / one_minus_q
    second_moment = probability * (1.0 + q) / one_minus_q**2

    value = float(
        alpha @ degrees
        + beta @ strengths
        + np.sum(np.where(off_diagonal, softplus, 0.0)) / 2.0
    )
    gradient = np.concatenate(
        [degrees - probability.sum(axis=1), strengths - mean_weight.sum(axis=1)]
    )
    link_variance = probability * (1.0 - probability)
    covariance = mean_weight * (1.0 - probability)
    weight_variance = second_moment - mean_weight**2
    return value, gradient, (link_variance, covariance, weight_variance)


def _hessian(terms: tuple[FloatArray, FloatArray, FloatArray]) -> FloatArray:
    # Each pair adds its covariance to both endpoints and to the pair entry.
    link_variance, covariance, weight_variance = (
        np.diag(term.sum(axis=1)) + term for term in terms
    )
    hessian: FloatArray = np.block(
        [[link_variance, covariance], [covariance, weight_variance]]
    )
    return hessian
