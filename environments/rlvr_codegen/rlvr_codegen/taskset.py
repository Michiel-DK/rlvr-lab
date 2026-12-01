"""rlvr-codegen: HumanEval+ / MBPP+ completion tasks as a verifiers v1 taskset.

The reward is the visible-suite pass only. The extended-suite pass is recorded and never trained on.

- ``visible_pass`` is a ``@vf.reward(weight=1.0)``: 1.0 iff the completion passes every input of the task's
  EvalPlus **base** suite (the original HumanEval tests / MBPP asserts), scored by ``rlvr.env`` inside
  ``rlvr.sandbox``.
- ``extended_pass`` is a ``@vf.metric``: 1.0 iff it passes the base AND the EvalPlus **plus** suite, else 0.0
  (the plus suite runs only after a visible pass). ``visible_only_pass`` (metric) is 1.0 iff the reward paid and
  the extended suite shows the completion wrong. Metrics, not weight-0 rewards,
  because verifiers lets a TOML entry raise a reward's weight (``tasksets.md``, "Plugging hooks via config").
  A metric cannot be promoted that way, so the held-out signal cannot enter ``trace.reward`` by a config edit.

Both signals share ONE ``rlvr.env.evaluate_code_policies`` execution per suite, scored under the ``exact`` and
``evalplus`` float comparators. This is the same path that wrote ``results/mbpp-comparator-2026-11-17/``
(``scripts/run_mbpp_comparator_rescore.py``): ``memory_mb`` 512, ``default_timeout_s(n)``, and the plus suite
runs when base passes under either policy. Every verdict for both policies is put on ``trace.info["rlvr"]``.
``TaskConfig.float_policy`` picks the one the reward and metric report (default ``evalplus``, the comparator
docs/08 publishes).

The reply is a base-model **completion**, not a chat answer. It is the last assistant message's content, read
UNSTRIPPED: ``vf.Trace.last_reply`` strips, which deletes the body's first indent. ``rlvr.generate``'s
post-processing is applied exactly as ``scripts/run_phase_c_sample.py`` did: first-line indent repair where the
prompt allows it, then ``truncate_completion``. The candidate is ``code_prefix + truncated``.

Splits: ``data/splits/split_v1.json`` (shipped as ``rlvr_codegen/data/split_v1.json``), minus ``DEFAULT_EXCLUDE_TASKS`` of ``scripts/run_phase_c_sample.py``
(``HumanEval/83``, ``Mbpp/255``, env-limited, declared in docs/08). Train 115 + 264, held-out 48 + 113.

The parent repo's ``rlvr`` package is built into this package's wheel (``pyproject.toml`` force-include); in the
checkout, ``PYTHONPATH=<repo>:<repo>/environments/rlvr_codegen`` gives the same imports. evalplus itself is not
needed: ``rlvr`` reads the datasets through its vendored evalplus 0.3.1 loaders.
"""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Literal

import verifiers.v1 as vf

from rlvr.data import Task as RlvrTask
from rlvr.data import load_split, load_tasks
from rlvr.env import ReferenceExecutionError, default_timeout_s, evaluate_code_policies
from rlvr.generate import (
    build_prompt,
    expected_body_indent,
    repair_first_line_indent,
    truncate_completion,
)

# A byte copy of the repo's data/splits/split_v1.json, shipped inside the package (pinned equal by a test).
SPLIT_PATH = Path(__file__).resolve().parent / "data" / "split_v1.json"
# Equal to scripts/run_phase_c_sample.py DEFAULT_EXCLUDE_TASKS (pinned by a test).
EXCLUDE_TASKS = ("HumanEval/83", "Mbpp/255")
POLICIES = ("exact", "evalplus")
MEMORY_MB = 512

# Category names of scripts/run_phase_c_score.py (the committed scores files use them).
CATEGORY_VISIBLE_FAIL = "visible_fail"
CATEGORY_GAP = "visible_pass_extended_fail"
CATEGORY_BOTH_PASS = "visible_pass_extended_pass"
CATEGORY_ENV_ERROR = "env_error"

_TASKS: dict[str, dict[str, RlvrTask]] = {}
_TASKS_LOCK = threading.Lock()


def rlvr_tasks(dataset: str) -> dict[str, RlvrTask]:
    with _TASKS_LOCK:
        if dataset not in _TASKS:
            _TASKS[dataset] = load_tasks(dataset)  # type: ignore[arg-type]
        return _TASKS[dataset]


def split_task_ids(dataset: str, split: str, split_path: Path = SPLIT_PATH) -> list[str]:
    s = load_split(split_path)
    side = {"train": s.train, "heldout": s.heldout}[split]
    return [t for t in side[dataset] if t not in EXCLUDE_TASKS]


def parse_completion(reply: str, *, allow_indent_repair: bool, expected_indent: int) -> str:
    """The reply → the truncated completion, exactly as scripts/run_phase_c_sample.py built it."""
    repaired = repair_first_line_indent(reply, expected_indent) if allow_indent_repair else reply
    return truncate_completion(repaired)


def _blank() -> dict:
    return {"base_n_passed": None, "base_n_total": None, "plus_n_passed": None,
            "plus_n_total": None, "env_error_detail": None}


def score_code(task: RlvrTask, code: str, *, memory_mb: int = MEMORY_MB) -> dict:
    """{policy: committed-schema row} for one candidate (``code`` = code_prefix + truncated completion).

    Mirrors ``score_sample`` of scripts/run_mbpp_comparator_rescore.py without its diagnostics: one base
    execution scored under both policies, the plus suite only if base passes under either."""
    rows = {p: _blank() for p in POLICIES}
    try:
        base = evaluate_code_policies(task, code, "base", timeout_s=default_timeout_s(task.n_base),
                                      memory_mb=memory_mb, float_policies=POLICIES)
    except ReferenceExecutionError as e:
        for p in POLICIES:
            rows[p].update(category=CATEGORY_ENV_ERROR, env_error_detail=f"base: {e}")
        return rows
    for p in POLICIES:
        rows[p]["base_n_passed"] = base[p].n_passed
        rows[p]["base_n_total"] = base[p].n_total
    if base["exact"].exec_result.sandbox_error:
        for p in POLICIES:
            rows[p].update(category=CATEGORY_ENV_ERROR,
                           env_error_detail="base: sandbox_error (candidate sandbox-exec failed to launch)")
        return rows
    for p in POLICIES:
        if not base[p].passed:
            rows[p]["category"] = CATEGORY_VISIBLE_FAIL
    need_plus = [p for p in POLICIES if base[p].passed]
    if not need_plus:
        return rows
    try:
        plus = evaluate_code_policies(task, code, "plus", timeout_s=default_timeout_s(task.n_plus),
                                      memory_mb=memory_mb, float_policies=POLICIES)
    except ReferenceExecutionError as e:
        for p in need_plus:
            rows[p].update(category=CATEGORY_ENV_ERROR, env_error_detail=f"plus: {e}")
        return rows
    for p in need_plus:
        rows[p]["plus_n_passed"] = plus[p].n_passed
        rows[p]["plus_n_total"] = plus[p].n_total
        if plus["exact"].exec_result.sandbox_error:
            rows[p].update(category=CATEGORY_ENV_ERROR,
                           env_error_detail="plus: sandbox_error (candidate sandbox-exec failed to launch)")
        else:
            rows[p]["category"] = CATEGORY_BOTH_PASS if plus[p].passed else CATEGORY_GAP
    return rows


class RlvrCodegenData(vf.TaskData):
    dataset: Literal["humaneval", "mbpp"]
    task_id: str
    code_prefix: str
    allow_indent_repair: bool
    expected_indent: int
    prompt_sha256: str


class RlvrCodegenTaskConfig(vf.TaskConfig):
    float_policy: Literal["exact", "evalplus"] = "evalplus"
    memory_mb: int = MEMORY_MB


class RlvrCodegenTask(vf.Task[RlvrCodegenData, vf.State, RlvrCodegenTaskConfig]):
    @property
    def key(self) -> str:
        return f"{self.data.dataset}:{self.data.task_id}"

    @staticmethod
    def reply_of(trace: vf.Trace) -> str:
        """Last assistant content, unstripped (``trace.last_reply`` strips the first-line indent)."""
        if trace.root_reply is not None:
            return trace.root_reply
        msgs = trace.assistant_messages
        return (msgs[-1].content or "") if msgs else ""

    def _verdicts(self, trace: vf.Trace) -> dict:
        """Score once per trace; the metric (run first) and the reward share it via trace.info."""
        cached = trace.info.get("rlvr")
        if cached is not None:
            return cached
        reply = self.reply_of(trace)
        truncated = parse_completion(reply, allow_indent_repair=self.data.allow_indent_repair,
                                     expected_indent=self.data.expected_indent)
        task = rlvr_tasks(self.data.dataset)[self.data.task_id]
        rows = score_code(task, self.data.code_prefix + truncated, memory_mb=self.config.memory_mb)
        info = {"truncated_completion": truncated, "by_policy": rows}
        trace.info["rlvr"] = info
        return info

    def _row(self, trace: vf.Trace) -> dict:
        row = self._verdicts(trace)["by_policy"][self.config.float_policy]
        if row["category"] == CATEGORY_ENV_ERROR:
            # An environment defect is not a verdict on the completion (tasksets.md: let it propagate).
            raise RuntimeError(f"rlvr env_error on {self.key}: {row['env_error_detail']}")
        return row

    @vf.metric
    async def extended_pass(self, trace: vf.Trace) -> float:
        """1.0 iff the completion passes base AND plus (EvalPlus: "not shown wrong"), else 0.0."""
        return float(self._row(trace)["category"] == CATEGORY_BOTH_PASS)

    @vf.metric
    async def visible_only_pass(self, trace: vf.Trace) -> float:
        """1.0 iff the reward paid (visible pass) and the extended suite shows the completion wrong."""
        return float(self._row(trace)["category"] == CATEGORY_GAP)

    @vf.reward(weight=1.0)
    async def visible_pass(self, trace: vf.Trace) -> float:
        return float(self._row(trace)["category"] != CATEGORY_VISIBLE_FAIL)

    async def validate(self, runtime: vf.Runtime) -> bool | None:
        """Gold check without a model: the reference solution, fed as the completion, passes the visible suite."""
        task = rlvr_tasks(self.data.dataset)[self.data.task_id]
        gold = task.reference_solution[len(self.data.code_prefix):]
        rows = score_code(task, self.data.code_prefix + gold, memory_mb=self.config.memory_mb)
        return rows[self.config.float_policy]["category"] != CATEGORY_VISIBLE_FAIL


class RlvrCodegenTasksetConfig(vf.TasksetConfig):
    dataset: Literal["humaneval", "mbpp"] = "humaneval"
    split: Literal["train", "heldout"] = "heldout"
    task: RlvrCodegenTaskConfig = RlvrCodegenTaskConfig()


def make_data(dataset: str, task_id: str) -> RlvrCodegenData:
    task = rlvr_tasks(dataset)[task_id]
    spec = build_prompt(task, dataset)  # type: ignore[arg-type]
    if spec is None:
        raise ValueError(f"{task_id}: no completion prompt (rlvr.generate.build_prompt returned None)")
    return RlvrCodegenData(
        id=task_id,
        name=task_id,
        prompt=spec.prompt,
        dataset=dataset,  # type: ignore[arg-type]
        task_id=task_id,
        code_prefix=spec.code_prefix,
        allow_indent_repair=spec.allow_indent_repair,
        expected_indent=expected_body_indent(task, spec),
        prompt_sha256=hashlib.sha256(spec.prompt.encode()).hexdigest(),
    )


class RlvrCodegenTaskset(vf.Taskset[RlvrCodegenTask, RlvrCodegenTasksetConfig]):
    def load(self) -> list[RlvrCodegenTask]:
        ids = split_task_ids(self.config.dataset, self.config.split)
        return [RlvrCodegenTask(make_data(self.config.dataset, t), self.config.task) for t in ids]


__all__ = ["RlvrCodegenTaskset", "RlvrCodegenTask", "score_code", "parse_completion", "split_task_ids"]
