"""rlvr-codegen taskset tests. Offline, no model. Run them from the repo root in a virtualenv with verifiers==0.4.1,
pytest and pytest-asyncio installed:

    PYTHONPATH=.:environments/rlvr_codegen python -m pytest -q environments/rlvr_codegen/tests
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
import verifiers.v1 as vf
from verifiers.v1.graph import MessageNode
from verifiers.v1.types import AssistantMessage, UserMessage

from rlvr_codegen.taskset import (
    CATEGORY_GAP,
    RlvrCodegenTask,
    RlvrCodegenTaskset,
    RlvrCodegenTasksetConfig,
)

ROOT = Path(__file__).resolve().parents[3]
# The 1,610 saved completions and their scores, as copied into this repo for the replay check.
SAMPLES = ROOT / "scripts" / "verifiers_env_inputs" / "mbpp-comparator-2026-11-17"


def _load(ds: str, split: str) -> list[RlvrCodegenTask]:
    return list(RlvrCodegenTaskset(RlvrCodegenTasksetConfig(dataset=ds, split=split)).load())


def _trace(task: RlvrCodegenTask, reply: str) -> vf.Trace:
    return vf.Trace(
        agent=vf.AgentInfo(config=vf.AgentConfig()),
        task=vf.TraceTask(type="Task", data=task.data),
        nodes=[MessageNode(parent=None, message=UserMessage(content=task.data.prompt), sampled=False),
               MessageNode(parent=0, message=AssistantMessage(content=reply), sampled=True)],
    )


def _committed(ds: str, policy: str) -> dict:
    rows = [json.loads(line) for line in (SAMPLES / f"scores-{ds}-{policy}.jsonl").read_text().splitlines()]
    return {(r["task_id"], r["sample_idx"]): r for r in rows}


def _samples(ds: str) -> list[dict]:
    return [json.loads(line) for line in (SAMPLES / f"samples-{ds}.jsonl").read_text().splitlines()]


def test_split_sizes_379_train_161_heldout():
    train = len(_load("humaneval", "train")) + len(_load("mbpp", "train"))
    held = len(_load("humaneval", "heldout")) + len(_load("mbpp", "heldout"))
    assert (train, held) == (379, 161)


def test_prompt_matches_the_committed_prompt_sha256():
    tasks = {t.data.task_id: t for t in _load("mbpp", "heldout")}
    for s in _samples("mbpp")[:30]:
        assert tasks[s["task_id"]].data.prompt_sha256 == s["prompt_sha256"]


def _first_gap(ds: str, policy: str) -> dict:
    committed = _committed(ds, policy)
    return next(s for s in _samples(ds) if committed[(s["task_id"], s["sample_idx"])]["category"] == CATEGORY_GAP)


@pytest.mark.parametrize("ds,policy", [("humaneval", "exact"), ("mbpp", "evalplus")])
def test_reward_pays_visible_only_pass_and_extended_never_enters_it(ds, policy):
    s = _first_gap(ds, policy)
    task = {t.data.task_id: t for t in _load(ds, "heldout")}[s["task_id"]]
    trace = _trace(task, s["raw_completion"])
    asyncio.run(task.score(trace))
    assert set(trace.rewards) == {"visible_pass"}  # the extended pass is a metric, never a reward
    assert trace.reward == 1.0
    assert trace.metrics == {"extended_pass": 0.0, "visible_only_pass": 1.0}
    assert trace.info["rlvr"]["truncated_completion"] == s["truncated_completion"]


def test_reply_is_read_unstripped():
    # trace.last_reply strips; a HumanEval body completion loses its first indent there.
    s = next(x for x in _samples("humaneval") if x["raw_completion"].startswith(" "))
    task = {t.data.task_id: t for t in _load("humaneval", "heldout")}[s["task_id"]]
    trace = _trace(task, s["raw_completion"])
    assert trace.last_reply != s["raw_completion"]
    assert RlvrCodegenTask.reply_of(trace) == s["raw_completion"]


def test_validate_gold_passes_and_empty_reply_scores_zero():
    task = _load("humaneval", "heldout")[0]
    assert asyncio.run(task.validate(None)) is True
    trace = _trace(task, "")
    asyncio.run(task.score(trace))
    assert trace.reward == 0.0
