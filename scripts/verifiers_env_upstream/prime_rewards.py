"""Prime Intellect's HumanEval and MBPP rewards, every execution inside rlvr.sandbox (lane verifiers-env).

Rules R4-R6 of predictions/verifiers-env.md, fixed before any completion was scored.

HumanEval (prime-envs ``environments/code/humaneval``): their ``HumanEvalTask.passed`` is IMPORTED from the
pinned clone and runs unmodified through a real ``vf.Trace``. Only the runtime is ours: ``SandboxRuntime.write``
puts the payload into a fresh sandbox workdir, and ``run_uv_script`` runs ``verify_sandboxed.py`` (their
``verify.py`` with the shim in ``verify.diff``) through ``rlvr.sandbox.run_untrusted``. The script bytes they
pass are checked against the pinned upstream sha256 before the shimmed copy is used.

MBPP (prime-environments ``environments/mbpp/mbpp.py``, v0 API, cannot import under verifiers 0.4.1):
``extract_code`` and ``pass_rate`` are ported line by line into ``MBPP_PASS_RATE_SOURCE``. That source runs as
one ``run_untrusted`` call per completion and prints one nonce-framed JSON verdict line.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from rlvr.sandbox import run_untrusted

HERE = Path(__file__).resolve().parent
VERIFY_SANDBOXED = (HERE / "verify_sandboxed.py").read_text()
#: sha256 of prime-envs 20ef7a4a environments/code/humaneval/humaneval/verify.py (the bytes their taskset sends).
VERIFY_UPSTREAM_SHA256 = "c1389dac2c11014980768c51d264b275aab560763ee0fe1c50097398e5d15bd8"
SANDBOX_WALL_S = 20.0
MEMORY_MB = 512


def fence(program: str) -> str:
    """Rule R4's adapter: the exact program (A) executes, as a chat reply's python block."""
    return "```python\n" + program + "\n```"


# --------------------------------------------------------------------------------------------------
# HumanEval: their task, our runtime
# --------------------------------------------------------------------------------------------------

@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str


class SandboxRuntime:
    """The two runtime calls ``HumanEvalTask.passed`` makes, served by rlvr.sandbox."""

    def __init__(self) -> None:
        self.workdir = Path(os.path.realpath(tempfile.mkdtemp(prefix="vfl-he-")))
        self.paths: dict[str, Path] = {}
        self.last: dict = {}

    async def write(self, path: str, data: bytes) -> None:
        local = self.workdir / Path(path).name
        local.write_bytes(data)
        self.paths[path] = local

    async def run_uv_script(self, script: bytes, args: list[str]) -> RunResult:
        got = hashlib.sha256(script).hexdigest()
        if got != VERIFY_UPSTREAM_SHA256:
            raise RuntimeError(f"verify.py bytes changed upstream: sha256 {got}")
        payload, timeout = args
        local = self.paths[payload]
        src = f"import sys\nsys.argv = ['verify.py', {str(local)!r}, {timeout!r}]\n" + VERIFY_SANDBOXED
        r = run_untrusted(src, timeout_s=SANDBOX_WALL_S, memory_mb=MEMORY_MB, workdir=self.workdir)
        self.last = {"timed_out": r.timed_out, "oom": r.oom, "cpu_limited": r.cpu_limited, "returncode": r.returncode,
                     "sandbox_error": r.sandbox_error, "duration_s": r.duration_s}
        verdict = [ln for ln in r.stdout.splitlines() if ln.startswith('{"passed":')]
        if r.sandbox_error or not verdict:
            return RunResult(exit_code=r.returncode or 1, stdout=r.stdout, stderr=r.stderr)
        return RunResult(exit_code=0, stdout=verdict[-1] + "\n", stderr=r.stderr)

    def close(self) -> None:
        shutil.rmtree(self.workdir, ignore_errors=True)


def import_prime_humaneval(prime_envs_root: Path):
    """Import ``humaneval.taskset`` from the pinned prime-envs clone (read-only)."""
    pkg = Path(prime_envs_root) / "environments" / "code" / "humaneval"
    if str(pkg) not in sys.path:
        sys.path.insert(0, str(pkg))
    import humaneval.taskset as he_taskset  # noqa: PLC0415

    return he_taskset


async def score_prime_humaneval(he_taskset, upstream_row: dict, reply: str) -> dict:
    """Their ``passed`` reward on ``reply`` → {status, cause, reward, sandbox}."""
    import verifiers.v1 as vf  # noqa: PLC0415
    from verifiers.v1.graph import MessageNode  # noqa: PLC0415
    from verifiers.v1.types import AssistantMessage, UserMessage  # noqa: PLC0415

    data = he_taskset.HumanEvalData(
        idx=0, name=upstream_row["task_id"], prompt=he_taskset.INSTRUCTION + upstream_row["prompt"],
        code_prompt=upstream_row["prompt"], test=upstream_row["test"], entry_point=upstream_row["entry_point"],
    )
    task = he_taskset.HumanEvalTask(data)
    trace = vf.Trace(
        agent=vf.AgentInfo(config=vf.AgentConfig()),
        task=vf.TraceTask(type="Task", data=data),
        nodes=[MessageNode(parent=None, message=UserMessage(content=data.prompt), sampled=False),
               MessageNode(parent=0, message=AssistantMessage(content=reply), sampled=True)],
    )
    rt = SandboxRuntime()
    try:
        try:
            await task.score(trace, rt)
        except Exception as e:  # noqa: BLE001 — their reward raises on a verify.py failure; record the cause
            cause = ("timeout" if rt.last.get("timed_out") else "timeout_cpu_limit" if rt.last.get("cpu_limited")
                     else "oom" if rt.last.get("oom") else f"verify_failed: {type(e).__name__}")
            return {"status": "unscored", "cause": cause, "reward": None, "sandbox": rt.last}
        rew = trace.rewards.get("passed")
        if rew is None:
            return {"status": "unscored", "cause": "no_reward_recorded", "reward": None, "sandbox": rt.last}
        return {"status": "scored", "cause": None, "reward": float(rew.score), "sandbox": rt.last}
    finally:
        rt.close()


def humaneval_parse_as_is(he_taskset, raw_completion: str, entry_point: str) -> str:
    """What their parser makes of the bare completion via ``trace.last_reply`` (which strips)."""
    code = he_taskset.find_code(raw_completion.strip())
    if not code.strip():
        return "empty"
    if re.search(rf"^def {re.escape(entry_point)}\s*\(", code, re.MULTILINE):
        return "full_function"
    return "body_first_indent_stripped" if raw_completion[:1].isspace() else "body_verbatim"


# --------------------------------------------------------------------------------------------------
# MBPP: pass_rate ported line by line (prime-environments cf220ee8 environments/mbpp/mbpp.py)
# --------------------------------------------------------------------------------------------------

def mbpp_extract_code(completion: str) -> str:
    """Upstream ``extract_code``: the first python block containing a function definition, else ""."""
    pattern = r"```python\s*\n(.*?)```"
    matches = re.findall(pattern, completion, re.DOTALL)
    return next((match.strip() for match in matches if "def " in match), "")


MBPP_PASS_RATE_SOURCE = r'''
import json as _vfl_json
_vfl_nonce = __NONCE__
_vfl_parsed_code = __CODE__
_vfl_test_list = __TESTS__
_vfl_test_setup = __SETUP__
passed = 0
total = len(_vfl_test_list)
for test in _vfl_test_list:
    try:
        exec(f"{_vfl_test_setup if _vfl_test_setup else ''}\n{_vfl_parsed_code}\n{test}", {})
        passed += 1
    except Exception as e:
        pass
print("\n" + _vfl_nonce + _vfl_json.dumps({"passed": passed, "total": total}), flush=True)
'''


def score_prime_mbpp(upstream_row: dict, reply: str) -> dict:
    """Their ``pass_rate`` on ``reply`` → {status, cause, reward, n_passed, n_total, sandbox}."""
    parsed_code = mbpp_extract_code(reply)
    test_list = upstream_row["test_list"]
    if not parsed_code:
        return {"status": "scored", "cause": "no_code_parsed", "reward": 0.0, "n_passed": 0,
                "n_total": len(test_list), "sandbox": None}
    test_setup = "\n".join(upstream_row["test_imports"])
    nonce = secrets.token_hex(8)
    src = (MBPP_PASS_RATE_SOURCE.replace("__NONCE__", repr(nonce)).replace("__CODE__", repr(parsed_code))
           .replace("__TESTS__", repr(list(test_list))).replace("__SETUP__", repr(test_setup)))
    r = run_untrusted(src, timeout_s=SANDBOX_WALL_S, memory_mb=MEMORY_MB)
    sb = {"timed_out": r.timed_out, "oom": r.oom, "cpu_limited": r.cpu_limited, "returncode": r.returncode,
          "sandbox_error": r.sandbox_error, "duration_s": r.duration_s}
    lines = [ln[len(nonce):] for ln in r.stdout.splitlines() if ln.startswith(nonce)]
    if r.sandbox_error or not lines:
        cause = ("sandbox_error" if r.sandbox_error else "timeout" if r.timed_out
                 else "timeout_cpu_limit" if r.cpu_limited else "oom" if r.oom
                 else f"no_verdict_exit_{r.returncode}")
        return {"status": "unscored", "cause": cause, "reward": None, "n_passed": None,
                "n_total": len(test_list), "sandbox": sb}
    v = json.loads(lines[-1])
    return {"status": "scored", "cause": None, "reward": v["passed"] / v["total"], "n_passed": v["passed"],
            "n_total": v["total"], "sandbox": sb}
