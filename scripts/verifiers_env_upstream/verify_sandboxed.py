# /// script
# dependencies = ["human-eval==1.0.3"]
# ///
"""Run HumanEval tests without exposing them to the candidate process."""

import json
import multiprocessing
import sys
import time
from pathlib import Path

from human_eval.execution import reliability_guard, swallow_io, time_limit

OUTER_GRACE = 1.0


def serve_candidate(connection, solution: str, entry_point: str) -> None:
    """Serve function calls from a process that never receives the tests."""
    reliability_guard()
    clock = time.monotonic
    connection.send(None)
    candidate = None
    while True:
        args, kwargs = connection.recv()
        started = clock()
        try:
            if candidate is None:
                namespace: dict = {}
                with swallow_io():
                    exec(solution, namespace)
                candidate = namespace[entry_point]
            with swallow_io():
                result = candidate(*args, **kwargs)
        except BaseException as error:
            outcome = False, clock() - started, error
        else:
            outcome = True, clock() - started, result
        connection.send(outcome)


def main() -> None:
    payload_path = Path(sys.argv[1])
    timeout = float(sys.argv[2])
    payload = json.loads(payload_path.read_text())
    payload_path.unlink()

    context = multiprocessing.get_context("spawn")
    calls, worker_calls = context.Pipe()
    worker = context.Process(
        target=serve_candidate,
        args=(worker_calls, payload["solution"], payload["entry_point"]),
    )
    worker.start()
    worker_calls.close()

    passed = False
    try:
        if not calls.poll(timeout + OUTER_GRACE):
            raise TimeoutError
        calls.recv()  # Exclude worker startup from the execution budget.
        deadline = time.monotonic() + timeout

        def candidate(*args, **kwargs):
            nonlocal deadline
            started = time.monotonic()
            remaining = deadline - started
            if remaining <= 0:
                raise TimeoutError
            calls.send((args, kwargs))
            if not calls.poll(remaining + OUTER_GRACE):
                raise TimeoutError
            succeeded, execution_time, value = calls.recv()
            finished = time.monotonic()
            deadline += max(0.0, finished - started - execution_time)
            if finished > deadline:
                raise TimeoutError
            if succeeded:
                return value
            raise value

        # Mirror HumanEval's timeout + 1 outer process cleanup bound.
        with time_limit(timeout + OUTER_GRACE):
            namespace: dict = {}
            exec(payload["prompt"], namespace)
            namespace[payload["entry_point"]] = candidate
            exec(payload["test"], namespace)
            namespace["check"](candidate)
            if time.monotonic() > deadline:
                raise TimeoutError
            passed = True
    except BaseException:
        pass
    finally:
        # SHIM (rlvr.sandbox allows signals only to the process itself, so worker.kill() raises EPERM):
        # close the parent's pipe end so the worker's recv() raises EOFError and it exits; bounded join.
        calls.close()
        worker.join(timeout + OUTER_GRACE)

    print(json.dumps({"passed": passed}), flush=True)  # SHIM: flush before a possible os._exit
    if worker.is_alive():  # SHIM: a worker stuck in the candidate (infinite loop) cannot be signalled
        import os
        os._exit(0)


if __name__ == "__main__":
    main()
