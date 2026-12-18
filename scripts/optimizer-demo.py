#!/usr/bin/env python3
"""Compare one user-supplied integer-sum candidate in disposable containers."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import subprocess
from dataclasses import asdict
from functools import partial
from pathlib import Path

from agent_runtime.optimizer.contract import MAX_SOURCE_BYTES
from agent_runtime.optimizer.docker_runner import run_candidate
from agent_runtime.optimizer.experiment import evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="Python file defining solve(values)")
    parser.add_argument("--image", default="python:3.12-alpine", help="preinstalled Docker image")
    args = parser.parse_args()
    with args.candidate.open("rb") as stream:
        content = stream.read(MAX_SOURCE_BYTES + 1)
    if not 0 < len(content) <= MAX_SOURCE_BYTES:
        parser.error("candidate source is empty or too large")
    try:
        source = content.decode("utf-8")
    except UnicodeDecodeError:
        parser.error("candidate must be UTF-8")
    image = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", args.image],
        check=True, capture_output=True, text=True, timeout=15,
    ).stdout.strip()
    result = asyncio.run(evaluate(
        source, training_seed=secrets.randbits(128), holdout_seed=secrets.randbits(128),
        runner=partial(run_candidate, image=image),
    ))
    print(json.dumps({
        "task": "integer-sum-v1", "candidate_sha256": hashlib.sha256(content).hexdigest(),
        "image_id": image, "repetitions": 3, "measurement": "host wall time including container startup",
        "result": asdict(result),
    }, indent=2))


if __name__ == "__main__":
    main()
