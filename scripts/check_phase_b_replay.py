#!/usr/bin/env python3
"""check for the Phase B replay: re-derives every number in
results/phase-b-replay-2026-11-30/summary.json and the README headline table from committed rows, or exits 1.

1. Inputs: the August rows and manifests hash to summary.json; each replay manifest names the August rows
   file and its sha256; each replay rows file hashes to its manifest and to summary.json.
2. Case set: per dataset and policy, the (task_id, mutant_id) set equals the August rows exactly.
3. One execution, two policies: per mutant the sandbox fields (kill_layer, duration_s, timed_out) are
   identical across policies; evalplus never passes fewer inputs than exact and never kills more strongly.
4. Recompute with this file's own counting (Wilson and the bootstrap, seed 20260814, from rlvr.metrics):
   per dataset and policy, and for August; each equals summary.json, and the replay manifests' metrics.
5. Diffs: every diff row is re-verified against both rows files, and every mutant whose category differs
   from August is in the diff (complete, not just correct). The within-run exact→evalplus list likewise.
6. Grading: P1–P3 and the kill clause recomputed from the registered numbers of predictions/phase-b-replay.md
   equal summary.json's grading.
7. README: the headline table this file renders from the recomputed numbers appears verbatim in README.md.

Usage: python scripts/check_phase_b_replay.py [--print-table]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rlvr.metrics import bootstrap_ci, wilson_interval  # noqa: E402

D = ROOT / "results/phase-b-replay-2026-11-30"
AUG = ROOT / "results/phase-b-2026-08-14"
DATASETS = ("humaneval", "mbpp")
POLICIES = ("exact", "evalplus")
SEED = 20260814
KV, KE, SB, ENV = "killed_by_visible", "killed_by_extended_only", "survived_both", "env_error"
STRENGTH = {KV: 2, KE: 1, SB: 0}
SANDBOX_FIELDS = tuple(f"{s}_{k}" for s in ("base", "plus") for k in ("kill_layer", "duration_s", "timed_out", "timeout_s"))
# The registered numbers (predictions/phase-b-replay.md, the predictions commit), typed in again here on purpose.
P1_MAX = {"humaneval": 12, "mbpp": 17}
P2_GAP = {"humaneval": (0.033, 0.039), "mbpp": (0.060, 0.068)}
P3_LESS = {"humaneval": (0, 5), "mbpp": (5, 40)}
P3_MOVE = {"humaneval": 0.002, "mbpp": 0.005}

fails: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def recount(rows: list[dict]) -> dict:
    """Own counting: tasks in first-appearance order (the rows files are task-ordered, as August's)."""
    order: list[str] = []
    per: dict[str, list[int]] = {}
    for r in rows:
        if r["task_id"] not in per:
            per[r["task_id"]] = [0, 0, 0, 0]
            order.append(r["task_id"])
        per[r["task_id"]][[KV, KE, SB, ENV].index(r["category"])] += 1
    kv = sum(v[0] for v in per.values())
    ke = sum(v[1] for v in per.values())
    sb = sum(v[2] for v in per.values())
    env = sum(v[3] for v in per.values())
    n = kv + ke + sb
    gaps = [((per[t][0] + per[t][1]) / sum(per[t][:3]) - per[t][0] / sum(per[t][:3])) for t in order if sum(per[t][:3])]
    vlo, vhi = wilson_interval(kv, n)
    elo, ehi = wilson_interval(kv + ke, n)
    glo, ghi = bootstrap_ci(gaps, seed=SEED)
    return {
        "n_mutants": len(rows), "n_valid": n, KV: kv, KE: ke, SB: sb, ENV: env,
        "visible": {"point": kv / n, "ci_lo": vlo, "ci_hi": vhi},
        "extended": {"point": (kv + ke) / n, "ci_lo": elo, "ci_hi": ehi},
        "gap_pooled": (kv + ke) / n - kv / n,
        "gap_task_mean": sum(gaps) / len(gaps), "gap_task_mean_ci": [glo, ghi],
        "n_tasks_with_valid_mutants": len(gaps),
    }


def same(a, b) -> bool:
    if isinstance(a, dict):
        return isinstance(b, dict) and set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def pp(x: float) -> str:
    return f"{100 * x:+.2f}"


def pct(s: dict) -> str:
    return f"{100 * s['point']:.2f}% ({100 * s['ci_lo']:.2f}–{100 * s['ci_hi']:.2f})"


def table(rc: dict) -> str:
    lines = [
        "| Dataset | Run | Visible suite | Extended suite | Gap pooled (pp) | Gap task-mean (pp, 95% CI) | killed_vis / ext_only / survived / env_error | changed vs Aug |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for ds in DATASETS:
        for run in ("august", "exact", "evalplus"):
            s = rc[ds][run]
            ch = "—" if run == "august" else str(rc[ds]["changed"][run])
            lo, hi = s["gap_task_mean_ci"]
            lines.append(
                f"| {ds} | {run if run != 'august' else 'Aug 14 (7f640cce)'} | {pct(s['visible'])} | {pct(s['extended'])} | "
                f"**{pp(s['gap_pooled'])}** | {pp(s['gap_task_mean'])} ({pp(lo)} – {pp(hi)}) | "
                f"{s[KV]} / {s[KE]} / {s[SB]} / {s[ENV]} | {ch} |"
            )
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print-table", action="store_true")
    args = ap.parse_args()
    summary = json.loads((D / "summary.json").read_text())
    rc: dict = {}
    for ds in DATASETS:
        e = summary["datasets"][ds]
        aug_p, augm_p = AUG / f"mutants-{ds}.jsonl", AUG / f"manifest-{ds}.json"
        check(sha(aug_p) == e["august"]["rows_sha256"], f"{ds}: August rows hash to summary.json")
        check(sha(augm_p) == e["august"]["manifest_sha256"], f"{ds}: August manifest hashes to summary.json")
        aug_rows = jl(aug_p)
        aug = {r["mutant_id"]: r for r in aug_rows}
        aug_keys = {(r["task_id"], r["mutant_id"]) for r in aug_rows}
        check(len(aug) == len(aug_rows), f"{ds}: August mutant_ids unique ({len(aug)})")
        augm = json.loads(augm_p.read_text())["metrics"]
        a = recount(aug_rows)
        check(same(a["gap_task_mean_ci"], augm["gap_ci"]) and a["gap_task_mean"] == augm["gap_point"]
              and a["gap_pooled"] == augm["gap_pooled"], f"{ds}: recount reproduces the August manifest gaps exactly")
        check(same(a, {k: e["august"][k] for k in a}), f"{ds}: August stats equal summary.json")
        check(same(summary["registered_task_mean_ci"][ds], augm["gap_ci"]), f"{ds}: registered CI is the August manifest's")
        rc[ds] = {"august": a, "changed": {}}
        rows_by = {}
        for p in POLICIES:
            rp, mp = D / f"mutants-{ds}-{p}.jsonl", D / f"manifest-{ds}-{p}.json"
            man = json.loads(mp.read_text())
            b = e["by_policy"][p]
            check(sha(rp) == b["rows_sha256"] == man["metrics"]["rows_sha256"], f"{ds}/{p}: rows hash to summary.json and manifest")
            check(man["config"]["baseline_rows_sha256"] == sha(aug_p), f"{ds}/{p}: manifest names the August rows by hash")
            check(man["config"]["float_policy"] == p and man["config"]["seed"] == SEED
                  and man["config"]["max_mutants_per_task"] == 20 and man["config"]["memory_mb"] == 512
                  and man["config"]["limit"] is None, f"{ds}/{p}: manifest config is the August one + policy")
            rows = jl(rp)
            check({(r["task_id"], r["mutant_id"]) for r in rows} == aug_keys and len(rows) == len(aug_rows),
                  f"{ds}/{p}: (task_id, mutant_id) set equals August ({len(rows)})")
            check(all(r["float_policy"] == p for r in rows), f"{ds}/{p}: every row carries its policy")
            s = recount(rows)
            rc[ds][p] = s
            check(same(s, {k: b[k] for k in s}), f"{ds}/{p}: stats recomputed equal summary.json")
            mm = man["metrics"]
            check(mm["gap_pooled"] == s["gap_pooled"] and mm["gap_point"] == s["gap_task_mean"] and same(mm["gap_ci"], s["gap_task_mean_ci"])
                  and mm["n_env_error"] == s[ENV] and mm["n_survived_both"] == s[SB], f"{ds}/{p}: stats equal the run manifest")
            rows_by[p] = {r["mutant_id"]: r for r in rows}
            # diffs: correct and complete
            dj = json.loads((D / f"diff-{ds}-{p}.json").read_text())
            check(sha(D / f"diff-{ds}-{p}.json") == b["diff_sha256"], f"{ds}/{p}: diff file hashes to summary.json")
            changed = {m for m, r in rows_by[p].items() if r["category"] != aug[m]["category"]}
            check({d["mutant_id"] for d in dj["rows"]} == changed and dj["n_changed"] == len(changed) == b["changed_vs_august"],
                  f"{ds}/{p}: diff lists exactly the {len(changed)} changed mutants")
            ok = True
            for d in dj["rows"]:
                r, o = rows_by[p][d["mutant_id"]], aug[d["mutant_id"]]
                ok &= (d["before"] == o["category"] and d["after"] == r["category"] and d["task_id"] == r["task_id"]
                       and d["base_kill_layer"] == r["base_kill_layer"] and d["base_duration_s"] == r["base_duration_s"]
                       and d["plus_kill_layer"] == r["plus_kill_layer"] and d["plus_duration_s"] == r["plus_duration_s"]
                       and d["before_counts"] == [o["base_n_passed"], o["base_n_total"], o["plus_n_passed"], o["plus_n_total"]]
                       and d["after_counts"] == [r["base_n_passed"], r["base_n_total"], r["plus_n_passed"], r["plus_n_total"]])
            check(ok, f"{ds}/{p}: every diff row re-verified against both rows files")
            tr = Counter(f"{aug[m]['category']} -> {rows_by[p][m]['category']}" for m in changed)
            check(same(dict(tr), b["transitions_vs_august"]), f"{ds}/{p}: transitions vs August equal summary.json")
            rc[ds]["changed"][p] = len(changed)
        ex, ev = rows_by["exact"], rows_by["evalplus"]
        check(all(all(ex[m][f] == ev[m][f] for f in SANDBOX_FIELDS) for m in ex), f"{ds}: one execution — sandbox fields equal across policies")
        check(all((ev[m]["base_n_passed"] or 0) >= (ex[m]["base_n_passed"] or 0) for m in ex), f"{ds}: evalplus never passes fewer base inputs")
        check(all(STRENGTH.get(ev[m]["category"], 9) <= STRENGTH.get(ex[m]["category"], 9) for m in ex), f"{ds}: evalplus never kills more strongly than exact")
        w = e["exact_to_evalplus_within_run"]
        wch = sorted((m for m in ex if ex[m]["category"] != ev[m]["category"]), key=lambda m: (ex[m]["task_id"], m))
        check(wch == w["mutant_ids"] and len(wch) == w["n_changed"], f"{ds}: within-run exact→evalplus list complete ({len(wch)})")
        less = sum(1 for m in wch if STRENGTH[ev[m]["category"]] < STRENGTH[ex[m]["category"]])
        move = rc[ds]["evalplus"]["gap_pooled"] - rc[ds]["exact"]["gap_pooled"]
        resc = sum(1 for m in ex if (ex[m]["base_n_passed"], ex[m]["plus_n_passed"]) != (ev[m]["base_n_passed"], ev[m]["plus_n_passed"]))
        check(resc == w["mutants_with_inputs_rescued"], f"{ds}: mutants with an input rescued by evalplus: {resc}")
        check(less == w["less_killed"] and move == w["pooled_gap_move"], f"{ds}: within-run less_killed {less}, pooled gap move {move:+.5f}")
        ft = json.loads((D / f"float-tasks-{ds}.json").read_text())
        check(sha(D / f"float-tasks-{ds}.json") == e["float_output_tasks"]["file_sha256"], f"{ds}: float-tasks file hashes to summary.json")
        flt = {t for t, v in ft.items() if (v.get("base_float_inputs") or 0) + (v.get("plus_float_inputs") or 0) > 0}
        a0 = sorted(t for t in flt if ft[t]["atol"] == 0)
        check(len(flt) == e["float_output_tasks"]["n_with_float_outputs"] and a0 == e["float_output_tasks"]["atol0_task_ids"],
              f"{ds}: float-output tasks {len(flt)} ({len(a0)} with atol 0)")
        on_a0 = sum(1 for m in ex if ex[m]["task_id"] in set(a0))
        check(on_a0 == w["mutants_on_atol0_float_tasks"], f"{ds}: mutants on atol-0 float-output tasks: {on_a0}")
        check(set(w["tasks"]) <= set(a0), f"{ds}: every within-run policy change sits on an atol-0 float-output task")
        rc[ds]["less"], rc[ds]["move"] = less, move

    # attribution repros: every repro file hashed and its counts re-derived
    reps = sorted(D.glob("repro-*.json"))
    check(sorted(summary["repro"]) == [p.name for p in reps], f"repro files listed in summary.json ({len(reps)})")
    for p in reps:
        r = json.loads(p.read_text())
        arms = {k: {"runs": len(v), "runs_passing_all": sum(1 for x in v if x["n_passed"] == x["n_total"])} for k, v in r.items() if isinstance(v, list)}
        check(sha(p) == summary["repro"][p.name]["sha256"] and same(arms, summary["repro"][p.name]["arms"]), f"{p.name}: {arms}")

    # grading
    g = summary["grading"]
    kill = []
    for ds in DATASETS:
        lo, hi = summary["registered_task_mean_ci"][ds]
        ex = rc[ds]["exact"]
        dj = json.loads((D / f"diff-{ds}-exact.json").read_text())
        more = sum(1 for d in dj["rows"] if d["before"] in STRENGTH and d["after"] in STRENGTH and STRENGTH[d["after"]] > STRENGTH[d["before"]])
        p1 = rc[ds]["changed"]["exact"] <= P1_MAX[ds] and more <= 2
        p2 = P2_GAP[ds][0] <= ex["gap_pooled"] <= P2_GAP[ds][1] and lo <= ex["gap_task_mean"] <= hi and ex[ENV] <= 2
        p3 = P3_LESS[ds][0] <= rc[ds]["less"] <= P3_LESS[ds][1] and abs(rc[ds]["move"]) <= P3_MOVE[ds]
        check(g[f"P1_{ds}"]["held"] == p1 and g[f"P1_{ds}"]["changed"] == rc[ds]["changed"]["exact"], f"{ds}: P1 held={p1} ({rc[ds]['changed']['exact']} changed, {more} more-killed)")
        check(g[f"P2_{ds}"]["held"] == p2, f"{ds}: P2 held={p2} (pooled {ex['gap_pooled']:.5f}, task-mean {ex['gap_task_mean']:.5f}, env_error {ex[ENV]})")
        check(g[f"P3_{ds}"]["held"] == p3, f"{ds}: P3 held={p3} (less-killed {rc[ds]['less']}, move {rc[ds]['move']:+.5f})")
        for p in POLICIES:
            if not lo <= rc[ds][p]["gap_pooled"] <= hi:
                kill.append(f"{ds}/{p}")
        if rc[ds]["changed"]["exact"] / ex["n_mutants"] > 0.02:
            kill.append(f"{ds}/exact >2% changed")
    for p in POLICIES:
        d_ok = rc["mbpp"][p]["gap_pooled"] > rc["humaneval"][p]["gap_pooled"]
        check(g[f"P3_direction_{p}"]["held"] == d_ok, f"{p}: MBPP gap > HumanEval gap = {d_ok}")
    check(summary["kill"]["fired"] == bool(kill), f"kill clause fired={bool(kill)} {kill}")

    t = table(rc)
    if args.print_table:
        print(t)
    readme = (D / "README.md").read_text() if (D / "README.md").exists() else ""
    check(t in readme, "README headline table equals the recomputed table")
    print(f"\n{len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
