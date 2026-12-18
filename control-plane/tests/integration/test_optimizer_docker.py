from __future__ import annotations

import asyncio
import os
import subprocess
import unittest

from agent_runtime.optimizer.contract import make_cases
from agent_runtime.optimizer.docker_runner import CandidateExecutionError, run_candidate
from agent_runtime.optimizer.experiment import evaluate


@unittest.skipUnless(os.getenv("RUN_OPTIMIZER_DOCKER_TEST") == "1", "requires Docker")
class OptimizerDockerTests(unittest.TestCase):
    def tearDown(self):
        running = subprocess.run(
            ["docker", "ps", "-aq", "--filter", "label=agent-runtime.resource=optimizer"],
            check=True, capture_output=True, text=True,
        )
        self.assertEqual(running.stdout.strip(), "")

    def test_correct_candidate_is_compared_with_host_oracle(self):
        result = asyncio.run(evaluate("def solve(values): return sum(values)",
                                      training_seed=1, holdout_seed=2))
        self.assertEqual(result.status, "measured")
        self.assertGreater(result.speedup, 0)

    def test_wrong_candidate_is_never_scored(self):
        result = asyncio.run(evaluate("def solve(values): return 0",
                                      training_seed=3, holdout_seed=4))
        self.assertEqual(result.status, "candidate_failed")
        self.assertIsNone(result.speedup)

    def test_candidate_has_no_docker_socket_or_external_network(self):
        source = '''import os, socket
def solve(values):
    assert not os.path.exists('/var/run/docker.sock')
    try:
        socket.create_connection(('1.1.1.1', 53), timeout=1)
    except OSError:
        return sum(values)
    raise RuntimeError('network unexpectedly available')
'''
        cases = make_cases(1, holdout=True)
        result = asyncio.run(run_candidate(source, cases))
        self.assertEqual(result.outputs, tuple(case.expected for case in cases))

    def test_timeout_and_output_flood_are_rejected(self):
        cases = make_cases(1, holdout=True)
        with self.assertRaises(CandidateExecutionError):
            asyncio.run(run_candidate("while True: pass", cases, timeout_seconds=2))
        with self.assertRaises(CandidateExecutionError):
            asyncio.run(run_candidate("print('x' * 100000)", cases))


if __name__ == "__main__":
    unittest.main()
