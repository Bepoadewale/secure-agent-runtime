"""Run one candidate in a fresh, offline, resource-limited Docker container.

The controller measures wall time and validates output outside the container.
No host paths, Docker socket, credentials, named volumes or network are passed
to candidate code. Docker is a local isolation boundary, not a virtual machine.
"""

from __future__ import annotations

import asyncio
import json
import time
from uuid import uuid4

from agent_runtime.optimizer.contract import MAX_RESPONSE_BYTES, MAX_SOURCE_BYTES, Case, Measurement

_WRAPPER = r"""
import json, sys
request = json.load(sys.stdin)
scope = {}
exec(compile(request['source'], '<candidate>', 'exec'), scope)
function = scope['solve']
results = [function(values) for values in request['inputs']]
sys.stdout.write(json.dumps(results, allow_nan=False, separators=(',', ':')))
"""


class CandidateExecutionError(RuntimeError):
    """An isolated run failed without returning candidate-controlled logs."""


async def _read_bounded(stream: asyncio.StreamReader, limit: int) -> bytes:
    data = bytearray()
    while True:
        chunk = await stream.read(min(4096, limit + 1 - len(data)))
        if not chunk:
            return bytes(data)
        data.extend(chunk)
        if len(data) > limit:
            raise CandidateExecutionError("candidate output exceeded its limit")


async def _finish(process, payload: bytes) -> tuple[bytes, bytes, int]:
    assert process.stdin and process.stdout and process.stderr
    process.stdin.write(payload)
    await process.stdin.drain()
    process.stdin.close()
    stdout, stderr, code = await asyncio.gather(
        _read_bounded(process.stdout, MAX_RESPONSE_BYTES),
        _read_bounded(process.stderr, MAX_RESPONSE_BYTES), process.wait(),
    )
    return stdout, stderr, code


async def _remove_container(docker: str, name: str) -> None:
    process = await asyncio.create_subprocess_exec(
        docker, "rm", "-f", name, stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await asyncio.wait_for(process.communicate(), timeout=10)
    except TimeoutError as error:
        process.kill()
        await process.wait()
        raise CandidateExecutionError("candidate container cleanup timed out") from error
    if process.returncode and b"No such container" not in stderr:
        raise CandidateExecutionError("candidate container cleanup could not be verified")


async def run_candidate(
    source: str, cases: tuple[Case, ...], *, image: str = "python:3.12-alpine",
    docker: str = "docker", timeout_seconds: float = 15,
) -> Measurement:
    """Execute a candidate without returning its logs or the hidden inputs."""
    if not isinstance(source, str) or not 0 < len(source.encode()) <= MAX_SOURCE_BYTES:
        raise ValueError("candidate source is empty or too large")
    if not cases or not 0 < timeout_seconds <= 60:
        raise ValueError("invalid isolated execution limits")
    payload = json.dumps({"source": source, "inputs": [case.values for case in cases]}).encode()
    name = f"agent-runtime-optimizer-{uuid4().hex}"
    start = time.monotonic()
    process = await asyncio.create_subprocess_exec(
        docker, "run", "--rm", "--name", name, "--pull", "never", "--network", "none",
        "--log-driver", "none", "--label", "agent-runtime.resource=optimizer",
        "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "32", "--memory", "256m", "--cpus", "1", "--user", "65532:65532",
        "--env", "HTTP_PROXY=", "--env", "HTTPS_PROXY=", "--env", "ALL_PROXY=",
        "--env", "http_proxy=", "--env", "https_proxy=", "--env", "all_proxy=",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--interactive", "--entrypoint", "python",
        image, "-I", "-c", _WRAPPER, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, _, code = await asyncio.wait_for(_finish(process, payload), timeout=timeout_seconds)
        elapsed = time.monotonic() - start
        if code != 0:
            raise CandidateExecutionError("candidate exited unsuccessfully")
        try:
            outputs = json.loads(stdout)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise CandidateExecutionError("candidate output was invalid") from error
        if not isinstance(outputs, list):
            raise CandidateExecutionError("candidate output was invalid")
        return Measurement(outputs=tuple(outputs), elapsed_seconds=elapsed)
    except TimeoutError as error:
        raise CandidateExecutionError("candidate exceeded its time limit") from error
    except (BrokenPipeError, ConnectionResetError) as error:
        raise CandidateExecutionError("candidate closed its input") from error
    finally:
        # Removing the named project container is safe even if Docker already removed it.
        try:
            await _remove_container(docker, name)
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                await process.wait()
