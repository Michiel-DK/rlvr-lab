#!/usr/bin/env python3
"""Lane verifiers-env replay: the 1,610 committed Phase C completions through (A) our verifiers v1 environment
and (B) Prime Intellect's HumanEval and MBPP rewards. Every execution runs inside rlvr.sandbox. No model is called.

Rules R1-R8 of predictions/verifiers-env.md. Writes, under --out:
  rows-{humaneval,mbpp}.jsonl   one line per completion: (A) verdicts both policies, reward, metrics, parse
                                check; (B) status, cause, reward, as-is parse status; timings
  mbpp-task-map.json            our Mbpp/N -> sanitized task_id N, how matched, unmatched with reason
  summary.json                  scripts/check_verifiers_env.derive() over the rows (the check re-derives it)

Run from the repo root, in a virtualenv with verifiers 0.4.1 installed (see environments/rlvr_codegen/README.md):
  PYTHONPATH=.:environments/rlvr_codegen python scripts/verifiers_env_replay.py \
      --prime-envs <clone of PrimeIntellect-ai/prime-envs at 20ef7a4a> [--workers 4] [--limit N --out <dir>]
--limit N scores the first N rows per dataset (the gate) and needs an --out other than the committed dir.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "verifiers_env_upstream"))
sys.path.insert(0, str(ROOT / "environments" / "rlvr_codegen"))

import verifiers.v1 as vf  # noqa: E402
from verifiers.v1.graph import MessageNode  # noqa: E402
from verifiers.v1.types import AssistantMessage, UserMessage  # noqa: E402

from check_verifiers_env import derive  # noqa: E402
from prime_rewards import (  # noqa: E402
    fence,
    humaneval_parse_as_is,
    import_prime_humaneval,
    mbpp_extract_code,
    score_prime_humaneval,
    score_prime_mbpp,
)
from rlvr_codegen.taskset import (  # noqa: E402
    POLICIES,
    RlvrCodegenTaskset,
    RlvrCodegenTasksetConfig,
    rlvr_tasks,
)

COMPARATOR = ROOT / "results" / "mbpp-comparator-2026-11-17"
DEFAULT_OUT = ROOT / "results" / "verifiers-env-2026-11-26"
DATASETS = ("humaneval", "mbpp")
ROW_FIELDS = ("category", "base_n_passed", "plus_n_passed")


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def task_sort_key(tid: str):
    return (tid.split("/")[0], int(tid.split("/")[1]))


def make_trace(data, reply: str) -> vf.Trace:
    return vf.Trace(
        agent=vf.AgentInfo(config=vf.AgentConfig()),
        task=vf.TraceTask(type="Task", data=data),
        nodes=[MessageNode(parent=None, message=UserMessage(content=data.prompt if isinstance(data.prompt, str) else ""),
                           sampled=False),
               MessageNode(parent=0, message=AssistantMessage(content=reply), sampled=True)],
    )


def build_mbpp_map(our_ids: list[str], upstream: dict) -> dict:
    theirs = {r["task_id"]: r for r in upstream["rows"]}
    tasks = rlvr_tasks("mbpp")
    out = []
    for tid in sorted(our_ids, key=task_sort_key):
        n = int(tid.split("/")[1])
        if n in theirs:
            contained = " ".join(theirs[n]["prompt"].split()) in " ".join(tasks[tid].prompt.split())
            out.append({"our_task_id": tid, "their_task_id": n, "how": "task id number (Mbpp/N == sanitized task_id N)",
                        "their_prompt_contained_in_ours": contained, "reason_unmatched": None})
        else:
            out.append({"our_task_id": tid, "their_task_id": None, "how": None, "their_prompt_contained_in_ours": None,
                        "reason_unmatched": f"no sanitized task_id {n} in Muennighoff/mbpp sanitized test (427 rows)"})
    return {"source": upstream["source"], "rule": "R6 of predictions/verifiers-env.md", "tasks": out}


def score_row(ds: str, s: dict, a_task, he_mod, he_up: dict, mbpp_up: dict, mbpp_map: dict) -> dict:
    key = (s["task_id"], s["sample_idx"])
    rt = rlvr_tasks(ds)[s["task_id"]]
    # ---- (A) our environment, through a real vf.Trace, the reply = the raw completion ----
    t0 = time.monotonic()
    trace = make_trace(a_task.data, s["raw_completion"])
    asyncio.run(a_task.score(trace))
    a_s = time.monotonic() - t0
    info = trace.info["rlvr"]
    a = {
        "prompt_sha256": a_task.data.prompt_sha256,
        "truncated_completion": info["truncated_completion"],
        "float_policy": a_task.config.float_policy,
        "reward": float(trace.reward),
        "rewards": {k: (None if v is None else {"score": v.score, "weight": v.weight}) for k, v in trace.rewards.items()},
        "metrics": dict(trace.metrics),
        "by_policy": {p: {f: info["by_policy"][p][f] for f in (*ROW_FIELDS, "env_error_detail")} for p in POLICIES},
    }
    # ---- (B) Prime Intellect's reward on the R4 adapter ----
    program = rt.prompt + s["code_prefix"] + s["truncated_completion"]
    reply = fence(program)
    t0 = time.monotonic()
    if ds == "humaneval":
        up = he_up[s["task_id"]]
        b = asyncio.run(score_prime_humaneval(he_mod, up, reply))
        b["parse_as_is"] = humaneval_parse_as_is(he_mod, s["raw_completion"], up["entry_point"])
        b["their_task_id"] = up["task_id"]
    else:
        n = mbpp_map[s["task_id"]]
        if n is None:
            b = {"status": "unmapped", "cause": "no sanitized task", "reward": None, "sandbox": None}
        else:
            b = score_prime_mbpp(mbpp_up[n], reply)
        b["parse_as_is"] = "code" if mbpp_extract_code(s["raw_completion"].strip()) else "no_code_parsed"
        b["their_task_id"] = n
    b_s = time.monotonic() - t0
    return {"task_id": key[0], "sample_idx": key[1], "dataset": ds, "a": a, "b": b,
            "timing_s": {"a": round(a_s, 3), "b": round(b_s, 3)}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prime-envs", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    if args.limit is not None and args.out.resolve() == DEFAULT_OUT.resolve():
        ap.error("--limit writes a partial replay: give an --out other than the committed results dir")
    args.out.mkdir(parents=True, exist_ok=True)

    comp = json.loads((COMPARATOR / "summary.json").read_text())
    for ds in DATASETS:
        got = hashlib.sha256((COMPARATOR / f"samples-{ds}.jsonl").read_bytes()).hexdigest()
        if got != comp["samples_sha256"][ds]:
            print(f"{ds}: samples sha256 {got} != committed {comp['samples_sha256'][ds]}: nothing scored")
            return 2

    he_mod = import_prime_humaneval(args.prime_envs)
    he_up_all = json.loads((DEFAULT_OUT / "upstream-openai_humaneval.json").read_text())
    he_up = {r["task_id"]: r for r in he_up_all["rows"]}
    mbpp_up_all = json.loads((DEFAULT_OUT / "upstream-mbpp-sanitized.json").read_text())
    mbpp_up = {r["task_id"]: r for r in mbpp_up_all["rows"]}

    a_tasks = {ds: {t.data.task_id: t for t in RlvrCodegenTaskset(
        RlvrCodegenTasksetConfig(dataset=ds, split="heldout")).load()} for ds in DATASETS}
    task_map = build_mbpp_map(sorted(a_tasks["mbpp"]), mbpp_up_all)
    (args.out / "mbpp-task-map.json").write_text(json.dumps(task_map, indent=1) + "\n")
    mbpp_map = {m["our_task_id"]: m["their_task_id"] for m in task_map["tasks"]}

    rows: dict[str, list[dict]] = {}
    for ds in DATASETS:
        samples = read_jsonl(COMPARATOR / f"samples-{ds}.jsonl")
        if args.limit is not None:
            samples = samples[: args.limit]
        print(f"{ds}: {len(samples)} completions", flush=True)
        done = []
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(score_row, ds, s, a_tasks[ds][s["task_id"]], he_mod, he_up, mbpp_up, mbpp_map)
                    for s in samples]
            for i, f in enumerate(futs, 1):
                done.append(f.result())
                if i % 100 == 0 or i == len(futs):
                    print(f"  {ds} {i}/{len(futs)}", flush=True)
        rows[ds] = sorted(done, key=lambda r: (task_sort_key(r["task_id"]), r["sample_idx"]))
        with open(args.out / f"rows-{ds}.jsonl", "w") as fh:
            for r in rows[ds]:
                fh.write(json.dumps(r, sort_keys=True) + "\n")

    if args.limit is not None:
        for ds in DATASETS:
            committed = {p: {(c["task_id"], c["sample_idx"]): c for c in read_jsonl(COMPARATOR / f"scores-{ds}-{p}.jsonl")}
                         for p in POLICIES}
            same = sum(all(r["a"]["by_policy"][p][f] == committed[p][(r["task_id"], r["sample_idx"])][f]
                           for p in POLICIES for f in ROW_FIELDS) for r in rows[ds])
            parse = sum(r["a"]["truncated_completion"] == s["truncated_completion"]
                        for r, s in zip(rows[ds], sorted(read_jsonl(COMPARATOR / f"samples-{ds}.jsonl")[: args.limit],
                                                         key=lambda x: (task_sort_key(x["task_id"]), x["sample_idx"]))))
            print(f"GATE {ds}: (A) rows identical to committed scores (both policies) {same}/{len(rows[ds])}; "
                  f"parse equals committed truncated_completion {parse}/{len(rows[ds])}; "
                  f"(B) statuses {sorted({(r['b']['status'], r['b'].get('cause')) for r in rows[ds]}, key=str)}")
        return 0

    summary = {"lane": "lab-rlvr-verifiers-env", "date": "2026-11-26", "predictions": "predictions/verifiers-env.md",
               "inputs": {"samples_sha256": comp["samples_sha256"],
                          "upstream_humaneval": he_up_all["source"], "upstream_mbpp": mbpp_up_all["source"]},
               "config": {"workers": args.workers, "memory_mb": 512, "sandbox_wall_s_prime": 20.0,
                          "prime_humaneval_timeout_s": 3.0, "float_policy_reward": "evalplus",
                          "ruler": {"humaneval": "exact", "mbpp": "evalplus"}}}
    summary.update(json.loads(json.dumps(derive(rows, task_map))))
    (args.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(summary["lessons_row"])
    print(json.dumps(summary["prediction"], indent=1))
    print(json.dumps(summary["decision"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
