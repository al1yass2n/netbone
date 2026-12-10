"""One tie tolerance for every comparison of computed floating-point values.

Two values that are equal on paper can differ in their last digits once a
computer has added or divided them: with inverse weights, the path 1/2 + 1/12
comes out as 0.58333333333333337 and the path 1/3 + 1/4 as 0.58333333333333326.
Every method and filter that asks "are these two computed values the same?"
uses the helpers here, so they all agree on the answer.

The tolerance is relative: two values tie when they differ by at most one part
in a billion of the larger one. Rounding adds roughly 2e-16 per arithmetic
step, so real ties stay far inside the tolerance, and values that really differ
are far outside it. Because the test is relative, multiplying all weights by
the same factor never changes which values tie.

Pass `scale` when the values are compared against zero or against a known
size, such as a correlation bounded by one or a remainder of a known total.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TIE_TOLERANCE = 1e-9
"""Largest relative difference at which two computed values count as equal."""


def is_tie(left: float, right: float, *, scale: float | None = None) -> bool:
    """Return whether two computed values are equal up to rounding.

    Args:
        left: First value.
        right: Second value.
        scale: Size the difference is measured against. Defaults to the larger
            of the two magnitudes, which makes the test relative.
    """

    if left == right:
        return True
    reference = max(abs(left), abs(right)) if scale is None else abs(scale)
    return abs(left - right) <= TIE_TOLERANCE * reference


def exceeds(left: float, right: float, *, scale: float | None = None) -> bool:
    """Return whether `left` is larger than `right` by more than rounding."""

    return left > right and not is_tie(left, right, scale=scale)


def at_least(left: float, right: float, *, scale: float | None = None) -> bool:
    """Return whether `left` is larger than or tied with `right`."""

    return left >= right or is_tie(left, right, scale=scale)


def tie_mask(values: pd.Series, target: float) -> pd.Series:
    """Return a boolean mask of the values that tie with `target`."""

    numbers = values.astype(float)
    reference = np.maximum(numbers.abs(), abs(target))
    return (numbers == target) | ((numbers - target).abs() <= TIE_TOLERANCE * reference)
