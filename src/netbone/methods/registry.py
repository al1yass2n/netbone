"""Registry for built-in scoring methods."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from netbone.exceptions import ConfigurationError, ValidationError
from netbone.methods._utils import REMOVED_DISTANCE_TRANSFORM
from netbone.methods.disparity import DISPARITY_METADATA, compute_disparity
from netbone.methods.doubly_stochastic import (
    DOUBLY_STOCHASTIC_METADATA,
    compute_doubly_stochastic,
)
from netbone.methods.ecm import ECM_METADATA, compute_ecm
from netbone.methods.edge_betweenness import (
    EDGE_BETWEENNESS_METADATA,
    compute_edge_betweenness,
)
from netbone.methods.edge_weight import EDGE_WEIGHT_METADATA, compute_edge_weight
from netbone.methods.glanb import GLANB_METADATA, compute_glanb
from netbone.methods.gspar import GSPAR_METADATA, compute_gspar
from netbone.methods.h_backbone import H_BACKBONE_METADATA, compute_h_backbone
from netbone.methods.lans import LANS_METADATA, compute_lans
from netbone.methods.link_prediction import (
    LINK_PREDICTION_METADATA,
    compute_link_prediction,
)
from netbone.methods.link_prediction_iforest import (
    LINK_PREDICTION_IFOREST_METADATA,
    compute_link_prediction_iforest,
)
from netbone.methods.link_salience import (
    LINK_SALIENCE_METADATA,
    compute_link_salience,
)
from netbone.methods.marginal_likelihood import (
    MARGINAL_LIKELIHOOD_METADATA,
    compute_marginal_likelihood,
)
from netbone.methods.maximum_spanning_forest import (
    MAXIMUM_SPANNING_FOREST_METADATA,
    compute_maximum_spanning_forest,
)
from netbone.methods.metric_distance_backbone import (
    METRIC_DISTANCE_BACKBONE_METADATA,
    compute_metric_distance_backbone,
)
from netbone.methods.modularity_backbone import (
    MODULARITY_BACKBONE_METADATA,
    compute_modularity_backbone,
)
from netbone.methods.multiple_linkage import (
    MULTIPLE_LINKAGE_METADATA,
    compute_multiple_linkage,
)
from netbone.methods.node_betweenness import (
    NODE_BETWEENNESS_METADATA,
    compute_node_betweenness,
)
from netbone.methods.node_degree import NODE_DEGREE_METADATA, compute_node_degree
from netbone.methods.node_strength import (
    NODE_STRENGTH_METADATA,
    compute_node_strength,
)
from netbone.methods.noise_corrected import (
    NOISE_CORRECTED_METADATA,
    compute_noise_corrected,
)
from netbone.methods.planar_maximally_filtered_graph import (
    PLANAR_MAXIMALLY_FILTERED_GRAPH_METADATA,
    compute_planar_maximally_filtered_graph,
)
from netbone.methods.primary_linkage import (
    PRIMARY_LINKAGE_METADATA,
    compute_primary_linkage,
)
from netbone.methods.ultrametric_distance_backbone import (
    ULTRAMETRIC_DISTANCE_BACKBONE_METADATA,
    compute_ultrametric_distance_backbone,
)
from netbone.network import AUTO_WEIGHT, CANONICAL_WEIGHT, WEIGHT_MEANINGS, Network
from netbone.results import MethodResult

MethodCompute = Callable[[Network, Mapping[str, object]], MethodResult]


@dataclass(frozen=True)
class MethodDefinition:
    """Registered scoring method metadata and execution hook."""

    name: str
    metadata: Mapping[str, object]
    compute: MethodCompute

    def __post_init__(self) -> None:
        """Freeze metadata for registry callers.

        ``weight_meanings`` defaults to ``("strength",)`` for methods that read
        weights and to ``()`` for methods that ignore them.
        """

        metadata = dict(self.metadata)
        if "weight_meanings" not in metadata:
            reads = metadata.get("weight_mode", "ignored") != "ignored"
            metadata["weight_meanings"] = ("strength",) if reads else ()
        object.__setattr__(self, "metadata", MappingProxyType(metadata))


WEIGHT_MODES = ("ignored", "optional", "required")
_DISTANCE_METHODS = frozenset(
    {
        "edge_betweenness",
        "glanb",
        "h_backbone",
        "link_prediction",
        "link_prediction_iforest",
        "link_salience",
        "metric_distance_backbone",
        "node_betweenness",
        "ultrametric_distance_backbone",
    }
)
_EDGE_REFERENCE = re.compile(r"\b(edge|Edge|arc|Arc) \((\d+), (\d+)\)")


def list_methods() -> tuple[str, ...]:
    """Return registered built-in method names."""

    return tuple(sorted(_METHODS))


def describe_method(name: str) -> dict[str, object]:
    """Return JSON-compatible metadata for a registered method."""

    return dict(get_method(name).metadata)


def get_method(name: str) -> MethodDefinition:
    """Return a registered method definition.

    Raises:
        ConfigurationError: If the method name is unknown.
    """

    try:
        return _METHODS[name]
    except KeyError as exc:
        allowed = ", ".join(list_methods())
        raise ConfigurationError(
            f"Unknown scoring method {name!r}. Available methods: {allowed}."
        ) from exc


def run_method(
    definition: MethodDefinition,
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    """Run a registered method with automatic weight resolution.

    Methods whose metadata declares ``weight_mode`` ``"optional"`` or
    ``"required"`` accept ``weight="auto"`` (the default). Auto uses the
    canonical ``weight`` edge attribute when every edge has it and runs
    unweighted when no edge has it. The resolved value is recorded in the
    returned ``MethodResult.parameters``. Validation messages that mention
    internal node ids are rewritten to use the network's original labels.

    Methods that read weights only as strengths refuse weights marked as
    distances, unless ``allow_distance=True`` is passed; then they run on the
    distances as given and say so in a warning.

    When the method reads a weight attribute, its meaning is recorded in
    ``result.parameters["weight_meaning"]``. Passing ``weight_meaning`` back,
    as a replayed configuration does, checks that the network still reads the
    weights the same way.
    """

    if "distance_transform" in parameters:
        raise ConfigurationError(REMOVED_DISTANCE_TRANSFORM)
    resolved_parameters = dict(parameters)
    allow_distance = resolved_parameters.pop("allow_distance", False)
    if not isinstance(allow_distance, bool):
        raise ConfigurationError(
            f"{definition.name} parameter 'allow_distance' must be a boolean."
        )
    expected_meaning = resolved_parameters.pop("weight_meaning", None)
    resolved_parameters, warnings = _resolve_weight_parameter(
        definition, network, resolved_parameters
    )
    resolved_weight = resolved_parameters.get("weight")
    weight = resolved_weight if isinstance(resolved_weight, str) else None
    reads_weight = (
        definition.metadata.get("weight_mode", "ignored") != "ignored"
        and weight is not None
    )
    if expected_meaning is not None:
        _check_expected_meaning(
            definition, network, weight if reads_weight else None, expected_meaning
        )
    distance_warning = _check_weight_meaning(
        definition, network, resolved_parameters, allow_distance=allow_distance
    )
    try:
        result = definition.compute(network, resolved_parameters)
    except ValidationError as exc:
        raise ValidationError(_with_original_labels(str(exc), network)) from exc
    if reads_weight:
        result = replace(
            result,
            parameters={
                **result.parameters,
                "weight_meaning": network.meaning_of(str(weight)),
            },
        )
    if distance_warning is not None:
        warnings = (*warnings, distance_warning)
        result = replace(
            result, parameters={**result.parameters, "allow_distance": True}
        )
    elif allow_distance:
        warnings = (
            *warnings,
            f"{definition.metadata.get('display_name', definition.name)} did not "
            "need allow_distance=True: it applies only to methods that read "
            "weights as strengths, on weights marked as distances.",
        )
    if warnings:
        result = replace(result, warnings=(*warnings, *result.warnings))
    return result


def _check_expected_meaning(
    definition: MethodDefinition,
    network: Network,
    weight: str | None,
    expected: object,
) -> None:
    if expected not in WEIGHT_MEANINGS:
        raise ConfigurationError(
            f"{definition.name} parameter 'weight_meaning' must be 'strength' or "
            f"'distance', got {expected!r}."
        )
    if weight is None:
        return
    actual = network.meaning_of(weight)
    if actual != expected:
        raise ValidationError(
            f"These settings read the {weight!r} weights as {expected}s, but "
            f"this network marks them as {actual}s. Load the network with "
            f"weight_meaning={expected!r} to repeat the run, or remove "
            "'weight_meaning' from the method parameters to use the network's "
            "meaning."
        )


def reads_weight_meaning(definition: MethodDefinition) -> bool:
    """Return whether a method follows the network's weight meaning."""

    meanings = definition.metadata.get("weight_meanings", ())
    return isinstance(meanings, tuple | list) and "distance" in meanings


def _check_weight_meaning(
    definition: MethodDefinition,
    network: Network,
    parameters: Mapping[str, object],
    *,
    allow_distance: bool,
) -> str | None:
    """Refuse distance weights for a method that reads weights as strengths."""

    weight = parameters.get("weight")
    mode = definition.metadata.get("weight_mode", "ignored")
    if mode == "ignored" or not isinstance(weight, str):
        return None
    if network.meaning_of(weight) != "distance" or reads_weight_meaning(definition):
        return None
    display_name = definition.metadata.get("display_name", definition.name)
    if not allow_distance:
        unweighted = (
            " Pass weight=None to run it without weights." if mode == "optional" else ""
        )
        raise ValidationError(
            f"{display_name} reads edge weights as strengths, where larger "
            f"means a stronger link, but the {weight!r} weights are marked as "
            "distances. Load the network with weight_meaning='strength' if the "
            "weights are strengths, score a network whose weights are "
            "strengths, or pass allow_distance=True to run it on the distances "
            f"anyway.{unweighted}"
        )
    return (
        f"{display_name} read the network's distances as strengths because "
        "allow_distance=True was passed, so longer links count as stronger ones."
    )


def _resolve_weight_parameter(
    definition: MethodDefinition,
    network: Network,
    parameters: Mapping[str, object],
) -> tuple[dict[str, object], tuple[str, ...]]:
    resolved = dict(parameters)
    mode = definition.metadata.get("weight_mode", "ignored")
    if mode == "ignored":
        # These methods never read weights, so any weight choice is accepted and
        # dropped. Naming an attribute gets a warning, since it has no effect.
        if "weight" not in resolved:
            return resolved, ()
        requested = resolved.pop("weight")
        if requested is None or requested == AUTO_WEIGHT:
            return resolved, ()
        if not isinstance(requested, str):
            raise ConfigurationError(
                f"{definition.name} parameter 'weight' must be a string or None."
            )
        return resolved, (
            f"{definition.metadata.get('display_name', definition.name)} ignores "
            f"edge weights, so weight={requested!r} has no effect.",
        )
    requested = resolved.get("weight", AUTO_WEIGHT)
    if requested != AUTO_WEIGHT:
        return resolved, ()

    weight = _auto_weight(network, definition)
    resolved["weight"] = weight
    warnings: tuple[str, ...] = ()
    if (
        weight is not None
        and network.meaning_of(weight) == "strength"
        and not network.weight_meaning_explicit
        and _uses_shortest_paths(definition.name, resolved)
    ):
        warnings = (
            f"{definition.metadata.get('display_name', definition.name)} used the "
            f"{weight!r} edge attribute as tie strength, so shortest paths use "
            "1 / weight as length. If larger weights mean longer or costlier "
            "links, load the network with weight_meaning='distance'.",
        )
    return resolved, warnings


def _uses_shortest_paths(method_name: str, parameters: Mapping[str, object]) -> bool:
    if method_name not in _DISTANCE_METHODS:
        return False
    if method_name == "link_prediction":
        return parameters.get("similarity") == "shortest_path"
    if method_name == "link_prediction_iforest":
        similarities = parameters.get("similarities")
        if isinstance(similarities, str):
            return similarities == "shortest_path"
        return isinstance(similarities, Sequence) and "shortest_path" in similarities
    return True


def _auto_weight(network: Network, definition: MethodDefinition) -> str | None:
    edge_count = network.edge_count
    weighted_count = sum(
        1
        for _, _, attributes in network.graph.edges(data=True)
        if CANONICAL_WEIGHT in attributes
    )
    required = definition.metadata.get("weight_mode") == "required"
    display_name = definition.metadata.get("display_name", definition.name)
    if edge_count == 0:
        return CANONICAL_WEIGHT if required else None
    if weighted_count == edge_count:
        return CANONICAL_WEIGHT
    if weighted_count == 0:
        if required:
            raise ValidationError(
                f"{display_name} requires edge weights, but no edge has a "
                f"{CANONICAL_WEIGHT!r} attribute. Pass weight='<attribute>' to use "
                "another edge attribute."
            )
        return None
    raise ValidationError(
        f"Only {weighted_count} of {edge_count} edges have a {CANONICAL_WEIGHT!r} "
        f"attribute, so {display_name} cannot tell whether the network is "
        "weighted. Add the missing weights, pass weight=None to ignore weights, "
        "or pass weight='<attribute>' explicitly."
    )


def _with_original_labels(message: str, network: Network) -> str:
    def edge_label(match: re.Match[str]) -> str:
        source_id, target_id = int(match.group(2)), int(match.group(3))
        if (
            source_id not in network.node_id_to_original
            or target_id not in network.node_id_to_original
        ):
            return match.group(0)
        source = network.node_id_to_original[source_id]
        target = network.node_id_to_original[target_id]
        return f"{match.group(1)} ({source!r}, {target!r})"

    return _EDGE_REFERENCE.sub(edge_label, message)


def _reject_unknown_parameters(
    method_name: str,
    parameters: Mapping[str, object],
    allowed: set[str],
) -> None:
    unknown_parameters = set(parameters).difference(allowed)
    if unknown_parameters:
        unknown = ", ".join(sorted(str(name) for name in unknown_parameters))
        raise ConfigurationError(
            f"{method_name} does not accept parameter(s): {unknown}."
        )


def _compute_edge_weight(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("edge_weight", parameters, {"weight"})
    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError("edge_weight parameter 'weight' must be a string.")
    return compute_edge_weight(network, weight=weight)


def _compute_disparity(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "disparity",
        parameters,
        {"leaf_policy", "pvalue_aggregation", "weight"},
    )
    weight = parameters.get("weight")
    pvalue_aggregation = parameters.get("pvalue_aggregation", "min")
    leaf_policy = parameters.get("leaf_policy", "zero")
    if not isinstance(weight, str):
        raise ConfigurationError("disparity parameter 'weight' must be a string.")
    if not isinstance(pvalue_aggregation, str):
        raise ConfigurationError(
            "disparity parameter 'pvalue_aggregation' must be a string."
        )
    if not isinstance(leaf_policy, str):
        raise ConfigurationError("disparity parameter 'leaf_policy' must be a string.")
    return compute_disparity(
        network,
        weight=weight,
        pvalue_aggregation=pvalue_aggregation,
        leaf_policy=leaf_policy,
    )


def _compute_edge_betweenness(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "edge_betweenness",
        parameters,
        {"normalized", "weight"},
    )
    weight = parameters.get("weight")
    normalized = parameters.get("normalized", True)
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "edge_betweenness parameter 'weight' must be a string or None."
        )
    if not isinstance(normalized, bool):
        raise ConfigurationError(
            "edge_betweenness parameter 'normalized' must be a boolean."
        )
    return compute_edge_betweenness(
        network,
        weight=weight,
        normalized=normalized,
    )


def _compute_doubly_stochastic(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "doubly_stochastic",
        parameters,
        {"epsilon", "epsilon_mode", "max_iterations", "tolerance", "weight"},
    )
    weight = parameters.get("weight")
    epsilon = parameters.get("epsilon", 1e-4)
    epsilon_mode = parameters.get("epsilon_mode", "relative")
    tolerance = parameters.get("tolerance", 1e-12)
    max_iterations = parameters.get("max_iterations", 1000)
    if not isinstance(weight, str):
        raise ConfigurationError(
            "doubly_stochastic parameter 'weight' must be a string."
        )
    if not isinstance(epsilon, float | int) or isinstance(epsilon, bool):
        raise ConfigurationError(
            "doubly_stochastic parameter 'epsilon' must be numeric."
        )
    if not isinstance(epsilon_mode, str):
        raise ConfigurationError(
            "doubly_stochastic parameter 'epsilon_mode' must be a string."
        )
    if not isinstance(tolerance, float | int) or isinstance(tolerance, bool):
        raise ConfigurationError(
            "doubly_stochastic parameter 'tolerance' must be numeric."
        )
    if not isinstance(max_iterations, int) or isinstance(max_iterations, bool):
        raise ConfigurationError(
            "doubly_stochastic parameter 'max_iterations' must be an integer."
        )
    return compute_doubly_stochastic(
        network,
        weight=weight,
        epsilon=float(epsilon),
        epsilon_mode=epsilon_mode,
        tolerance=float(tolerance),
        max_iterations=max_iterations,
    )


def _compute_glanb(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("glanb", parameters, {"c", "weight"})
    weight = parameters.get("weight")
    c = parameters.get("c")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError("glanb parameter 'weight' must be a string or None.")
    if c is None:
        raise ConfigurationError("glanb requires numeric parameter 'c'.")
    if not isinstance(c, float | int) or isinstance(c, bool):
        raise ConfigurationError("glanb parameter 'c' must be numeric.")
    return compute_glanb(network, weight=weight, c=float(c))


def _distance_backbone_parameters(
    method_name: str,
    parameters: Mapping[str, object],
) -> str:
    _reject_unknown_parameters(
        method_name,
        parameters,
        {"weight"},
    )
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError(f"{method_name} parameter 'weight' must be a string.")
    return weight


def _compute_metric_distance_backbone(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    weight = _distance_backbone_parameters("metric_distance_backbone", parameters)
    return compute_metric_distance_backbone(network, weight=weight)


def _compute_ultrametric_distance_backbone(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    weight = _distance_backbone_parameters("ultrametric_distance_backbone", parameters)
    return compute_ultrametric_distance_backbone(network, weight=weight)


def _compute_gspar(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("gspar", parameters, set())
    return compute_gspar(network)


def _compute_h_backbone(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "h_backbone",
        parameters,
        {"weight"},
    )
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError("h_backbone parameter 'weight' must be a string.")
    return compute_h_backbone(
        network,
        weight=weight,
    )


def _compute_link_salience(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "link_salience",
        parameters,
        {"weight"},
    )
    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError("link_salience parameter 'weight' must be a string.")
    return compute_link_salience(
        network,
        weight=weight,
    )


def _compute_link_prediction(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "link_prediction",
        parameters,
        {"epsilon", "similarity", "weight", "weight_alpha"},
    )

    similarity = parameters.get("similarity")
    if not isinstance(similarity, str):
        raise ConfigurationError(
            "link_prediction requires string parameter 'similarity'."
        )
    epsilon = parameters.get("epsilon", 1.0)
    if not isinstance(epsilon, float | int) or isinstance(epsilon, bool):
        raise ConfigurationError("link_prediction parameter 'epsilon' must be numeric.")
    if similarity != "local_path" and "epsilon" in parameters:
        raise ConfigurationError(
            "link_prediction parameter 'epsilon' only applies when "
            "similarity='local_path'."
        )
    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "link_prediction parameter 'weight' must be a string or None."
        )
    weight_alpha = parameters.get("weight_alpha", 1.0)
    if not isinstance(weight_alpha, float | int) or isinstance(weight_alpha, bool):
        raise ConfigurationError(
            "link_prediction parameter 'weight_alpha' must be numeric."
        )
    if weight is None and "weight_alpha" in parameters:
        raise ConfigurationError(
            "link_prediction parameter 'weight_alpha' only applies when "
            "parameter 'weight' is provided."
        )
    return compute_link_prediction(
        network,
        similarity=similarity,
        epsilon=float(epsilon),
        weight=weight,
        weight_alpha=float(weight_alpha),
    )


def _compute_link_prediction_iforest(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "link_prediction_iforest",
        parameters,
        {
            "bootstrap",
            "epsilon",
            "max_features",
            "max_samples",
            "n_estimators",
            "random_state",
            "similarities",
            "weight",
            "weight_alpha",
        },
    )

    similarities_value = parameters.get("similarities")
    selected_similarities: tuple[str, ...]
    if isinstance(similarities_value, str):
        similarities: str | Sequence[str] = similarities_value
        selected_similarities = (similarities_value,)
    elif isinstance(similarities_value, Sequence) and all(
        isinstance(value, str) for value in similarities_value
    ):
        similarities = [str(value) for value in similarities_value]
        selected_similarities = tuple(similarities)
    else:
        raise ConfigurationError(
            "link_prediction_iforest requires parameter 'similarities' as a string "
            "or an ordered sequence of strings."
        )

    epsilon = parameters.get("epsilon", 1.0)
    if not isinstance(epsilon, float | int) or isinstance(epsilon, bool):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'epsilon' must be numeric."
        )
    if "local_path" not in selected_similarities and "epsilon" in parameters:
        raise ConfigurationError(
            "link_prediction_iforest parameter 'epsilon' only applies when "
            "'local_path' is included in parameter 'similarities'."
        )

    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'weight' must be a string or None."
        )
    weight_alpha = parameters.get("weight_alpha", 1.0)
    if not isinstance(weight_alpha, float | int) or isinstance(weight_alpha, bool):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'weight_alpha' must be numeric."
        )
    if weight is None and "weight_alpha" in parameters:
        raise ConfigurationError(
            "link_prediction_iforest parameter 'weight_alpha' only applies when "
            "parameter 'weight' is provided."
        )

    n_estimators = parameters.get("n_estimators", 100)
    if not isinstance(n_estimators, int) or isinstance(n_estimators, bool):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'n_estimators' must be an integer."
        )
    max_samples = parameters.get("max_samples", "auto")
    if isinstance(max_samples, bool) or not isinstance(max_samples, str | int | float):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'max_samples' must be 'auto' or numeric."
        )
    max_features = parameters.get("max_features", 1.0)
    if isinstance(max_features, bool) or not isinstance(max_features, int | float):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'max_features' must be numeric."
        )
    bootstrap = parameters.get("bootstrap", False)
    if not isinstance(bootstrap, bool):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'bootstrap' must be a boolean."
        )
    random_state = parameters.get("random_state", 0)
    if not isinstance(random_state, int) or isinstance(random_state, bool):
        raise ConfigurationError(
            "link_prediction_iforest parameter 'random_state' must be an integer."
        )

    return compute_link_prediction_iforest(
        network,
        similarities=similarities,
        epsilon=float(epsilon),
        weight=weight,
        weight_alpha=float(weight_alpha),
        n_estimators=n_estimators,
        max_samples=max_samples,
        max_features=max_features,
        bootstrap=bootstrap,
        random_state=random_state,
    )


def _compute_lans(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "lans",
        parameters,
        {"leaf_policy", "pvalue_aggregation", "weight"},
    )
    weight = parameters.get("weight")
    pvalue_aggregation = parameters.get("pvalue_aggregation", "min")
    leaf_policy = parameters.get("leaf_policy", "zero")
    if not isinstance(weight, str):
        raise ConfigurationError("lans parameter 'weight' must be a string.")
    if not isinstance(pvalue_aggregation, str):
        raise ConfigurationError(
            "lans parameter 'pvalue_aggregation' must be a string."
        )
    if not isinstance(leaf_policy, str):
        raise ConfigurationError("lans parameter 'leaf_policy' must be a string.")
    return compute_lans(
        network,
        weight=weight,
        pvalue_aggregation=pvalue_aggregation,
        leaf_policy=leaf_policy,
    )


def _compute_noise_corrected(
    network: Network, parameters: Mapping[str, object]
) -> MethodResult:
    _reject_unknown_parameters("noise_corrected", parameters, {"weight"})
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError("noise_corrected parameter 'weight' must be a string.")
    return compute_noise_corrected(network, weight=weight)


def _compute_marginal_likelihood(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("marginal_likelihood", parameters, {"weight"})
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError(
            "marginal_likelihood parameter 'weight' must be a string."
        )
    return compute_marginal_likelihood(network, weight=weight)


def _compute_ecm(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "ecm", parameters, {"max_iterations", "tolerance", "weight"}
    )
    weight = parameters.get("weight")
    tolerance = parameters.get("tolerance", 1e-8)
    max_iterations = parameters.get("max_iterations", 200)
    if not isinstance(weight, str):
        raise ConfigurationError("ecm parameter 'weight' must be a string.")
    if not isinstance(tolerance, float | int) or isinstance(tolerance, bool):
        raise ConfigurationError("ecm parameter 'tolerance' must be numeric.")
    if not isinstance(max_iterations, int) or isinstance(max_iterations, bool):
        raise ConfigurationError("ecm parameter 'max_iterations' must be an integer.")
    return compute_ecm(
        network,
        weight=weight,
        tolerance=float(tolerance),
        max_iterations=max_iterations,
    )


def _compute_modularity_backbone(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "modularity_backbone", parameters, {"random_state", "vitality", "weight"}
    )
    weight = parameters.get("weight")
    random_state = parameters.get("random_state", 0)
    vitality = parameters.get("vitality", "absolute")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "modularity_backbone parameter 'weight' must be a string or None."
        )
    if not isinstance(random_state, int) or isinstance(random_state, bool):
        raise ConfigurationError(
            "modularity_backbone parameter 'random_state' must be an integer."
        )
    if not isinstance(vitality, str):
        raise ConfigurationError(
            "modularity_backbone parameter 'vitality' must be a string."
        )
    return compute_modularity_backbone(
        network, weight=weight, random_state=random_state, vitality=vitality
    )


def _compute_maximum_spanning_forest(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("maximum_spanning_forest", parameters, {"weight"})
    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "maximum_spanning_forest parameter 'weight' must be a string or None."
        )
    return compute_maximum_spanning_forest(network, weight=weight)


def _compute_multiple_linkage(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("multiple_linkage", parameters, {"weight"})
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError(
            "multiple_linkage parameter 'weight' must be a string."
        )
    return compute_multiple_linkage(network, weight=weight)


def _compute_node_degree(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("node_degree", parameters, set())
    return compute_node_degree(network)


def _compute_node_strength(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("node_strength", parameters, {"direction", "weight"})
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError("node_strength parameter 'weight' must be a string.")
    direction = parameters.get("direction", "total")
    if not isinstance(direction, str):
        raise ConfigurationError(
            "node_strength parameter 'direction' must be a string."
        )
    return compute_node_strength(network, weight=weight, direction=direction)


def _compute_node_betweenness(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "node_betweenness",
        parameters,
        {"endpoints", "normalized", "weight"},
    )
    weight = parameters.get("weight")
    normalized = parameters.get("normalized", True)
    endpoints = parameters.get("endpoints", False)
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "node_betweenness parameter 'weight' must be a string or None."
        )
    if not isinstance(normalized, bool):
        raise ConfigurationError(
            "node_betweenness parameter 'normalized' must be a boolean."
        )
    if not isinstance(endpoints, bool):
        raise ConfigurationError(
            "node_betweenness parameter 'endpoints' must be a boolean."
        )
    return compute_node_betweenness(
        network,
        weight=weight,
        normalized=normalized,
        endpoints=endpoints,
    )


def _compute_planar_maximally_filtered_graph(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters(
        "planar_maximally_filtered_graph",
        parameters,
        {"weight"},
    )
    weight = parameters.get("weight")
    if weight is not None and not isinstance(weight, str):
        raise ConfigurationError(
            "planar_maximally_filtered_graph parameter 'weight' must be a string or "
            "None."
        )
    return compute_planar_maximally_filtered_graph(network, weight=weight)


def _compute_primary_linkage(
    network: Network,
    parameters: Mapping[str, object],
) -> MethodResult:
    _reject_unknown_parameters("primary_linkage", parameters, {"weight"})
    weight = parameters.get("weight")
    if not isinstance(weight, str):
        raise ConfigurationError("primary_linkage parameter 'weight' must be a string.")
    return compute_primary_linkage(network, weight=weight)


_METHODS: dict[str, MethodDefinition] = {
    "ecm": MethodDefinition(
        name="ecm",
        metadata=ECM_METADATA,
        compute=_compute_ecm,
    ),
    "edge_weight": MethodDefinition(
        name="edge_weight",
        metadata=EDGE_WEIGHT_METADATA,
        compute=_compute_edge_weight,
    ),
    "edge_betweenness": MethodDefinition(
        name="edge_betweenness",
        metadata=EDGE_BETWEENNESS_METADATA,
        compute=_compute_edge_betweenness,
    ),
    "disparity": MethodDefinition(
        name="disparity",
        metadata=DISPARITY_METADATA,
        compute=_compute_disparity,
    ),
    "doubly_stochastic": MethodDefinition(
        name="doubly_stochastic",
        metadata=DOUBLY_STOCHASTIC_METADATA,
        compute=_compute_doubly_stochastic,
    ),
    "glanb": MethodDefinition(
        name="glanb",
        metadata=GLANB_METADATA,
        compute=_compute_glanb,
    ),
    "gspar": MethodDefinition(
        name="gspar",
        metadata=GSPAR_METADATA,
        compute=_compute_gspar,
    ),
    "h_backbone": MethodDefinition(
        name="h_backbone",
        metadata=H_BACKBONE_METADATA,
        compute=_compute_h_backbone,
    ),
    "lans": MethodDefinition(
        name="lans",
        metadata=LANS_METADATA,
        compute=_compute_lans,
    ),
    "link_salience": MethodDefinition(
        name="link_salience",
        metadata=LINK_SALIENCE_METADATA,
        compute=_compute_link_salience,
    ),
    "link_prediction": MethodDefinition(
        name="link_prediction",
        metadata=LINK_PREDICTION_METADATA,
        compute=_compute_link_prediction,
    ),
    "link_prediction_iforest": MethodDefinition(
        name="link_prediction_iforest",
        metadata=LINK_PREDICTION_IFOREST_METADATA,
        compute=_compute_link_prediction_iforest,
    ),
    "maximum_spanning_forest": MethodDefinition(
        name="maximum_spanning_forest",
        metadata=MAXIMUM_SPANNING_FOREST_METADATA,
        compute=_compute_maximum_spanning_forest,
    ),
    "marginal_likelihood": MethodDefinition(
        name="marginal_likelihood",
        metadata=MARGINAL_LIKELIHOOD_METADATA,
        compute=_compute_marginal_likelihood,
    ),
    "noise_corrected": MethodDefinition(
        name="noise_corrected",
        metadata=NOISE_CORRECTED_METADATA,
        compute=_compute_noise_corrected,
    ),
    "metric_distance_backbone": MethodDefinition(
        name="metric_distance_backbone",
        metadata=METRIC_DISTANCE_BACKBONE_METADATA,
        compute=_compute_metric_distance_backbone,
    ),
    "ultrametric_distance_backbone": MethodDefinition(
        name="ultrametric_distance_backbone",
        metadata=ULTRAMETRIC_DISTANCE_BACKBONE_METADATA,
        compute=_compute_ultrametric_distance_backbone,
    ),
    "modularity_backbone": MethodDefinition(
        name="modularity_backbone",
        metadata=MODULARITY_BACKBONE_METADATA,
        compute=_compute_modularity_backbone,
    ),
    "multiple_linkage": MethodDefinition(
        name="multiple_linkage",
        metadata=MULTIPLE_LINKAGE_METADATA,
        compute=_compute_multiple_linkage,
    ),
    "node_degree": MethodDefinition(
        name="node_degree",
        metadata=NODE_DEGREE_METADATA,
        compute=_compute_node_degree,
    ),
    "node_strength": MethodDefinition(
        name="node_strength",
        metadata=NODE_STRENGTH_METADATA,
        compute=_compute_node_strength,
    ),
    "node_betweenness": MethodDefinition(
        name="node_betweenness",
        metadata=NODE_BETWEENNESS_METADATA,
        compute=_compute_node_betweenness,
    ),
    "planar_maximally_filtered_graph": MethodDefinition(
        name="planar_maximally_filtered_graph",
        metadata=PLANAR_MAXIMALLY_FILTERED_GRAPH_METADATA,
        compute=_compute_planar_maximally_filtered_graph,
    ),
    "primary_linkage": MethodDefinition(
        name="primary_linkage",
        metadata=PRIMARY_LINKAGE_METADATA,
        compute=_compute_primary_linkage,
    ),
}
