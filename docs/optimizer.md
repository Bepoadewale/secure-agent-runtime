# Python optimisation evaluator: first slice

This experimental slice compares one supplied Python function against a fixed
integer-sum baseline. A trusted controller generates separate training and
holdout cases, checks every output against Python's sum, and measures elapsed
wall time outside candidate containers. An incorrect, failed or timed-out
candidate receives no performance score.

Each run starts a fresh, offline Docker container with a read-only root, an
unprivileged user, dropped capabilities, limited CPU, memory, process count,
temporary storage, output and time. It passes no named volume, host directory,
Docker socket or cloud credentials. Containers are project-named and removed
after execution. Docker is not VM-equivalent isolation.

To run a comparison, install `python:3.12-alpine` locally, create a UTF-8 file
with `def solve(values): ...`, and run:

```sh
PYTHONPATH=control-plane/src python3.12 scripts/optimizer-demo.py examples/optimizer_candidate.py
```

The result contains a source digest, image ID and three repetitions. Seeds,
case inputs, candidate stdout and stderr are not included in the report.
Results include container startup and communication overhead; they are useful
for evaluating this harness, not fine-grained function performance claims.

This is not yet an automated AI optimiser. Model-driven candidate generation,
durable trial records, reproducible private holdout management, independent
harness tamper analysis, a controlled 100-trial experiment and performance
measurements that exclude startup overhead remain future work. A holdout cannot
be hidden from a candidate during its own execution; it must be protected from
the candidate generator and repeated adaptive probing. Do not treat one passing
comparison as proof of arbitrary-program equivalence or secure hostile-code
execution.

## Validation on 18 December 2026

- `PYTHONPATH=control-plane/src python3.12 -m unittest discover -s control-plane/tests/unit -p test_optimizer.py -v` — four contract tests passed.
- `RUN_OPTIMIZER_DOCKER_TEST=1 PYTHONPATH=control-plane/src python3.12 -m unittest discover -s control-plane/tests/integration -p test_optimizer_docker.py -v` — four Docker tests passed, including network/socket denial, timeout and output limits, and container absence.
- `PYTHONPATH=control-plane/src python3.12 scripts/optimizer-demo.py examples/optimizer_candidate.py` — completed three paired comparisons on local Docker. The example is manually authored; its result includes startup overhead and is not a performance claim.
- Ruff passed for the evaluator, its tests and demo. Docker image ID was `sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc`.

No local named volumes were created or removed by these optimiser tests. Full
repository CI has not been run for this change.
