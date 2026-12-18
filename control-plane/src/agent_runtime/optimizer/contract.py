"""Trusted correctness and measurement contract for a small Python task.

This module never executes candidate code. Its caller must use a separately
isolated executor, and must measure elapsed time outside the candidate process.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from statistics import median

MAX_SOURCE_BYTES = 16_384
MAX_RESPONSE_BYTES = 4_096


@dataclass(frozen=True)
class Case:
    values: tuple[int, ...]
    expected: int


@dataclass(frozen=True)
class Measurement:
    outputs: tuple[object, ...]
    elapsed_seconds: float


@dataclass(frozen=True)
class Comparison:
    status: str
    baseline_median_seconds: float | None = None
    candidate_median_seconds: float | None = None
    speedup: float | None = None


def make_cases(seed: int, *, holdout: bool) -> tuple[Case, ...]:
    """Build integer-sum cases without exposing a holdout seed to a generator."""
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**128:
        raise ValueError("case seed must be an unsigned 128-bit integer")
    rng = random.Random(seed)
    sizes = (0, 1, 17, 257, 4096) if not holdout else (2, 19, 503, 8192)
    cases = []
    for size in sizes:
        values = tuple(rng.randint(-100_000, 100_000) for _ in range(size))
        cases.append(Case(values=values, expected=sum(values)))
    return tuple(cases)


def _matches(measurement: Measurement, cases: tuple[Case, ...]) -> bool:
    return (
        len(measurement.outputs) == len(cases)
        and all(type(result) is int and result == case.expected
                for result, case in zip(measurement.outputs, cases, strict=True))
        and isinstance(measurement.elapsed_seconds, (int, float))
        and not isinstance(measurement.elapsed_seconds, bool)
        and math.isfinite(measurement.elapsed_seconds)
        and measurement.elapsed_seconds > 0
    )


def compare(
    cases: tuple[Case, ...], baseline: tuple[Measurement, ...],
    candidate: tuple[Measurement, ...], *, minimum_repetitions: int = 3,
) -> Comparison:
    """Reject invalid observations before reporting a median timing ratio."""
    if not cases or minimum_repetitions < 3 or len(baseline) != len(candidate):
        return Comparison(status="invalid_measurements")
    if len(baseline) < minimum_repetitions:
        return Comparison(status="insufficient_measurements")
    if not all(_matches(item, cases) for item in baseline):
        return Comparison(status="invalid_baseline")
    if not all(_matches(item, cases) for item in candidate):
        return Comparison(status="candidate_failed")
    base = median(item.elapsed_seconds for item in baseline)
    measured = median(item.elapsed_seconds for item in candidate)
    return Comparison(status="measured", baseline_median_seconds=base,
                      candidate_median_seconds=measured, speedup=base / measured)
