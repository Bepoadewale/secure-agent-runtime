"""Compare a candidate with a fixed baseline, using a trusted host-side oracle."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from agent_runtime.optimizer.contract import Case, Comparison, Measurement, compare, make_cases
from agent_runtime.optimizer.docker_runner import CandidateExecutionError, run_candidate

BASELINE = """def solve(values):
    total = 0
    for value in values:
        total += value
    return total
"""

Runner = Callable[[str, tuple[Case, ...]], Awaitable[Measurement]]


async def evaluate(
    candidate_source: str, *, training_seed: int, holdout_seed: int,
    repetitions: int = 3, runner: Runner = run_candidate,
) -> Comparison:
    """Validate every run on training and holdout inputs before scoring it.

    Seeds are supplied by the trusted controller and must not be provided to
    the candidate generator. Only the final aggregate leaves this function.
    """
    if training_seed == holdout_seed or not 3 <= repetitions <= 20:
        raise ValueError("independent seeds and 3 to 20 repetitions are required")
    cases = make_cases(training_seed, holdout=False) + make_cases(holdout_seed, holdout=True)
    baseline: list[Measurement] = []
    candidate: list[Measurement] = []
    for index in range(repetitions):
        # Alternating order reduces systematic timing bias without trusting the candidate clock.
        order = ((BASELINE, baseline), (candidate_source, candidate))
        for source, observations in order if index % 2 == 0 else reversed(order):
            try:
                observations.append(await runner(source, cases))
            except CandidateExecutionError:
                return Comparison(status="baseline_execution_failed" if observations is baseline
                                  else "candidate_execution_failed")
    return compare(cases, tuple(baseline), tuple(candidate), minimum_repetitions=repetitions)
