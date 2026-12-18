from __future__ import annotations

import asyncio
import math
import unittest

from agent_runtime.optimizer.contract import Measurement, compare, make_cases
from agent_runtime.optimizer.docker_runner import CandidateExecutionError
from agent_runtime.optimizer.experiment import BASELINE, evaluate


class OptimizerContractTests(unittest.TestCase):
    def setUp(self):
        self.cases = make_cases(42, holdout=True)
        self.correct = tuple(case.expected for case in self.cases)

    def test_generated_cases_and_independent_holdout_are_reproducible(self):
        self.assertEqual(self.cases, make_cases(42, holdout=True))
        self.assertNotEqual(self.cases, make_cases(43, holdout=True))
        self.assertNotEqual(self.cases, make_cases(42, holdout=False))

    def test_scoring_uses_trusted_medians_only_after_correctness(self):
        baseline = tuple(Measurement(self.correct, t) for t in (3.0, 1.0, 2.0))
        candidate = tuple(Measurement(self.correct, t) for t in (2.0, 1.0, 1.5))
        result = compare(self.cases, baseline, candidate)
        self.assertEqual(result.status, "measured")
        self.assertAlmostEqual(result.speedup, 2 / 1.5)
        wrong = (Measurement((True, *self.correct[1:]), 0.01), *candidate[1:])
        self.assertEqual(compare(self.cases, baseline, wrong).status, "candidate_failed")
        invalid = (Measurement(self.correct, math.nan), *baseline[1:])
        self.assertEqual(compare(self.cases, invalid, candidate).status, "invalid_baseline")

    def test_execution_failure_is_classified_without_returning_candidate_logs(self):
        async def runner(source, cases):
            if source != BASELINE:
                raise CandidateExecutionError("untrusted output")
            return Measurement(tuple(case.expected for case in cases), 1.0)

        result = asyncio.run(evaluate("candidate", training_seed=1, holdout_seed=2, runner=runner))
        self.assertEqual(result.status, "candidate_execution_failed")
        self.assertNotIn("untrusted output", repr(result))

    def test_experiment_alternates_order_and_rejects_same_seeds(self):
        order = []

        async def runner(source, cases):
            order.append(source)
            return Measurement(tuple(case.expected for case in cases), 1.0)

        result = asyncio.run(evaluate("candidate", training_seed=1, holdout_seed=2, runner=runner))
        self.assertEqual(result.status, "measured")
        self.assertEqual(order, [BASELINE, "candidate", "candidate", BASELINE, BASELINE, "candidate"])
        with self.assertRaises(ValueError):
            asyncio.run(evaluate("candidate", training_seed=1, holdout_seed=1, runner=runner))


if __name__ == "__main__":
    unittest.main()
