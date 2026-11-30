#!/usr/bin/env python3
"""Check for lane verifiers-env: re-derive every number in summary.json and in the README's proposed LESSONS row.

Every number is derived from the committed rows files ``results/verifiers-env-2026-11-26/rows-{humaneval,mbpp}.jsonl``
and ``mbpp-task-map.json``, plus the committed inputs. Exits 1 on any mismatch, and also when the samples files'
sha256 or the rows' identity drifts from the committed inputs. Stdlib only; run with the lab interpreter:

    PYTHONPATH=. .venv/bin/python scripts/check_verifiers_env.py [--dir results/verifiers-env-2026-11-26]

The ruler (prediction rule R7): "fails EvalPlus" = (A)'s category is not visible_pass_extended_pass, under the
``exact`` policy for HumanEval and ``evalplus`` for MBPP. ``derive`` is the one definition of every number. The
replay (scripts/verifiers_env_replay.py) writes summary.json with it, and this script recomputes it from the rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIR = ROOT / "results" / "verifiers-env-2026-11-26"
# Public lab: these two private-lab result dirs are not in this repo; byte copies of the files the check reads
# are under scripts/verifiers_env_inputs/ (see its README.md).
INPUTS = ROOT / "scripts" / "verifiers_env_inputs"
COMPARATOR = INPUTS / "mbpp-comparator-2026-11-17"
GRADES = INPUTS / "extended-overreject-2026-11-16" / "grades.json"
DATASETS = ("humaneval", "mbpp")
POLICIES = ("exact", "evalplus")
RULER = {"humaneval": "exact", "mbpp": "evalplus"}
BOTH_PASS = "visible_pass_extended_pass"
GAP = "visible_pass_extended_fail"
VISIBLE_FAIL = "visible_fail"
#: kill (2): a reward's false-pass number is withheld when fewer than this share of completions is scorable.
SCORABLE_MIN = 0.80
#: operator flip (brief header): "publish and file" needs Prime Intellect's HumanEval reward to pay >= 5% of the
#: visible-passing completions that fail EvalPlus.
FLIP_MIN = 0.05


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def wilson(k: int, n: int, z: float = 1.959963984540054) -> dict:
    if n == 0:
        return {"k": k, "n": n, "point": None, "lo": None, "hi": None}
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"k": k, "n": n, "point": p, "lo": max(0.0, c - h), "hi": min(1.0, c + h)}


def committed_counts() -> dict:
    s = json.loads((COMPARATOR / "summary.json").read_text())
    return {ds: {p: {"visible_passers": s["splits"][ds]["by_policy"][p]["visible_passers"],
                     "visible_pass_extended_fail": s["splits"][ds]["by_policy"][p]["visible_pass_extended_fail"]}
                 for p in POLICIES} for ds in DATASETS}


REDACTIONS = INPUTS / "REDACTIONS.json"
REDACTED_USED: list[str] = []


def input_sha256(p: Path) -> str:
    """Public lab: a leak-gate-redacted input reports its original sha256 only if its bytes are exactly the recorded
    redacted copy (scripts/verifiers_env_inputs/REDACTIONS.json). Any other change still fails the check."""
    rel = p.relative_to(INPUTS).as_posix() if p.is_relative_to(INPUTS) else None
    red = json.loads(REDACTIONS.read_text())["files"].get(rel) if REDACTIONS.exists() and rel else None
    h = sha256_file(p)
    if red is None:
        return h
    if h != red["redacted_sha256"]:
        return h
    REDACTED_USED.append(rel)
    return red["original_sha256"]


def _in(x, lo, hi) -> bool:
    return x is not None and lo <= x <= hi


def derive(rows: dict[str, list[dict]], task_map: dict) -> dict:
    """Every number the lane posts, from the rows files (+ the committed inputs they point at)."""
    committed = committed_counts()
    comp_summary = json.loads((COMPARATOR / "summary.json").read_text())
    out: dict = {"datasets": {}}
    for ds in DATASETS:
        rs = rows[ds]
        ruler = RULER[ds]
        d: dict = {"n_rows": len(rs)}
        # ---- inputs ----
        d["samples_sha256"] = input_sha256(COMPARATOR / f"samples-{ds}.jsonl")
        d["samples_sha256_matches_committed"] = d["samples_sha256"] == comp_summary["samples_sha256"][ds]
        samples = {(r["task_id"], r["sample_idx"]): r for r in read_jsonl(COMPARATOR / f"samples-{ds}.jsonl")}
        d["row_keys_match_samples"] = {(r["task_id"], r["sample_idx"]) for r in rs} == set(samples) \
            and len(rs) == len(samples)
        # ---- (A) ----
        a: dict = {}
        a["parse_equals_committed_truncated"] = sum(
            r["a"]["truncated_completion"] == samples[(r["task_id"], r["sample_idx"])]["truncated_completion"]
            for r in rs)
        a["prompt_sha256_matches"] = sum(
            r["a"]["prompt_sha256"] == samples[(r["task_id"], r["sample_idx"])]["prompt_sha256"] for r in rs)
        a["by_policy"] = {}
        for p in POLICIES:
            committed_rows = {(c["task_id"], c["sample_idx"]): c for c in read_jsonl(COMPARATOR / f"scores-{ds}-{p}.jsonl")}
            cats = [r["a"]["by_policy"][p]["category"] for r in rs]
            mism = [f"{r['task_id']}#{r['sample_idx']}" for r in rs
                    if any(r["a"]["by_policy"][p][f] != committed_rows[(r["task_id"], r["sample_idx"])][f]
                           for f in ("category", "base_n_passed", "plus_n_passed"))]
            vis = sum(c in (BOTH_PASS, GAP) for c in cats)
            gap = sum(c == GAP for c in cats)
            a["by_policy"][p] = {
                "visible_passers": vis, "visible_pass_extended_fail": gap,
                "env_error": sum(c == "env_error" for c in cats),
                "rows_matching_committed": len(rs) - len(mism), "rows_mismatching_committed": mism,
                "committed_visible_passers": committed[ds][p]["visible_passers"],
                "committed_visible_pass_extended_fail": committed[ds][p]["visible_pass_extended_fail"],
            }
        a["reward_equals_visible_pass_under_float_policy"] = sum(
            r["a"]["reward"] == float(r["a"]["by_policy"][r["a"]["float_policy"]]["category"] in (BOTH_PASS, GAP))
            for r in rs)
        a["reward_sum"] = sum(r["a"]["reward"] for r in rs)
        a["extended_pass_metric_sum"] = sum(r["a"]["metrics"]["extended_pass"] for r in rs)
        a["visible_only_pass_metric_sum"] = sum(r["a"]["metrics"]["visible_only_pass"] for r in rs)
        a["kill1_fired"] = any(
            a["by_policy"][p]["visible_passers"] != committed[ds][p]["visible_passers"]
            or a["by_policy"][p]["visible_pass_extended_fail"] != committed[ds][p]["visible_pass_extended_fail"]
            for p in POLICIES)
        d["a"] = a
        # ---- (B) ----
        b: dict = {}
        fails_evalplus = {(r["task_id"], r["sample_idx"]): r["a"]["by_policy"][ruler]["category"] != BOTH_PASS for r in rs}
        a_visible = {(r["task_id"], r["sample_idx"]): r["a"]["by_policy"][ruler]["category"] in (BOTH_PASS, GAP) for r in rs}
        a_gap = {(r["task_id"], r["sample_idx"]) for r in rs if r["a"]["by_policy"][ruler]["category"] == GAP}
        by_cause: dict[str, int] = {}
        for r in rs:
            st = r["b"]["status"]
            cause = r["b"].get("cause")
            if st == "scored" and cause == "no_code_parsed":
                key = "parser_error: no_code_parsed"
            elif st == "scored":
                continue
            else:
                key = f"{st}: {cause}"
            by_cause[key] = by_cause.get(key, 0) + 1
        scorable = [r for r in rs if r["b"]["status"] == "scored" and r["b"].get("cause") != "no_code_parsed"]
        scored = [r for r in rs if r["b"]["status"] == "scored"]
        b["n_scorable"] = len(scorable)
        b["scorable_share"] = len(scorable) / len(rs) if rs else None
        b["not_scorable_by_cause"] = dict(sorted(by_cause.items()))
        b["kill2_fired"] = b["scorable_share"] is None or b["scorable_share"] < SCORABLE_MIN
        as_is: dict[str, int] = {}
        for r in rs:
            as_is[r["b"]["parse_as_is"]] = as_is.get(r["b"]["parse_as_is"], 0) + 1
        b["parse_as_is"] = dict(sorted(as_is.items()))
        key = lambda r: (r["task_id"], r["sample_idx"])  # noqa: E731
        pays = [r for r in scored if r["b"]["reward"] == 1.0]
        b["their_reward_1"] = len(pays)
        b["their_reward_partial"] = sum(0.0 < r["b"]["reward"] < 1.0 for r in scored)
        b["their_reward_0"] = sum(r["b"]["reward"] == 0.0 for r in scored)
        b["their_reward_1_and_fails_evalplus"] = sum(fails_evalplus[key(r)] for r in pays)
        b["their_reward_1_and_fails_visible"] = sum(not a_visible[key(r)] for r in pays)
        b["false_pass_share"] = wilson(b["their_reward_1_and_fails_evalplus"], len(pays))
        b["their_reward_1_minus_a_visible"] = sum(not a_visible[key(r)] for r in pays)
        b["a_visible_minus_their_reward_1"] = sum(a_visible[key(r)] and r["b"]["reward"] != 1.0 for r in scored)
        b["sym_diff_vs_a_visible"] = b["their_reward_1_minus_a_visible"] + b["a_visible_minus_their_reward_1"]
        b["sym_diff_share_of_scored"] = b["sym_diff_vs_a_visible"] / len(scored) if scored else None
        b["partial_share_of_scored"] = b["their_reward_partial"] / len(scored) if scored else None
        gap_rows = [r for r in rs if key(r) in a_gap]
        paid_gap = [f"{r['task_id']}#{r['sample_idx']}" for r in gap_rows
                    if r["b"]["status"] == "scored" and r["b"]["reward"] == 1.0]
        b["a_gap_rows"] = len(gap_rows)
        b["a_gap_rows_scored"] = sum(r["b"]["status"] == "scored" for r in gap_rows)
        b["a_gap_rows_paid"] = len(paid_gap)
        b["a_gap_rows_paid_ids"] = paid_gap
        b["a_gap_paid_share"] = wilson(len(paid_gap), len(gap_rows))
        # hand grades of the 44 exact-policy gap programs (lane extended-overreject, 16 Nov): what the paid gap rows are
        grades = {f"{g['task_id']}#{g['sample_idx']}": g["grade"] for g in json.loads(GRADES.read_text())}
        hg: dict[str, int] = {}
        for rid in paid_gap:
            hg[grades.get(rid, "not graded")] = hg.get(grades.get(rid, "not graded"), 0) + 1
        b["a_gap_rows_paid_by_hand_grade"] = dict(sorted(hg.items()))
        b["a_gap_rows_paid_not_wrong_ids"] = [rid for rid in paid_gap if grades.get(rid) != "WRONG"]
        b["their_reward_1_and_fails_visible_ids"] = [f"{r['task_id']}#{r['sample_idx']}" for r in pays
                                                    if not a_visible[key(r)]]
        d["b"] = b
        out["datasets"][ds] = d
    # ---- MBPP mapping ----
    mapped = [m for m in task_map["tasks"] if m["their_task_id"] is not None]
    out["mbpp_map"] = {
        "our_tasks": len(task_map["tasks"]), "mapped": len(mapped),
        "unmapped": len(task_map["tasks"]) - len(mapped),
        "mapped_prompt_contained": sum(bool(m["their_prompt_contained_in_ours"]) for m in mapped),
        "mapped_samples": sum(r["b"]["status"] != "unmapped" for r in rows["mbpp"]),
    }
    # ---- prediction verdicts (ranges from predictions/verifiers-env.md) ----
    he, mb = out["datasets"]["humaneval"]["b"], out["datasets"]["mbpp"]["b"]
    fp_he = he["false_pass_share"]["point"]
    fp_mb = mb["false_pass_share"]["point"]
    out["prediction"] = {
        "A_exact_counts": not (out["datasets"]["humaneval"]["a"]["kill1_fired"] or out["datasets"]["mbpp"]["a"]["kill1_fired"]),
        "B_he_reward1_in_118_128": _in(he["their_reward_1"], 118, 128),
        "B_he_reward1_fails_evalplus_in_13_17": _in(he["their_reward_1_and_fails_evalplus"], 13, 17),
        "B_he_false_pass_share_in_9_15pct": _in(fp_he, 0.09, 0.15),
        "B_mbpp_mapped_at_least_90": out["mbpp_map"]["mapped"] >= 90,
        "B_mbpp_sym_diff_at_most_5pct": _in(mb["sym_diff_share_of_scored"], 0.0, 0.05),
        "B_mbpp_partial_in_8_20pct": _in(mb["partial_share_of_scored"], 0.08, 0.20),
        "B_mbpp_false_pass_share_in_8_16pct": _in(fp_mb, 0.08, 0.16),
        "kill1_fired": out["datasets"]["humaneval"]["a"]["kill1_fired"] or out["datasets"]["mbpp"]["a"]["kill1_fired"],
        "kill2_fired_humaneval": he["kill2_fired"],
        "kill2_fired_mbpp": mb["kill2_fired"],
    }
    # operator decision line (brief header): publish-and-file iff the port re-derives the committed counts exactly
    # AND Prime Intellect's HumanEval reward pays >= 5% of the visible-passing completions that fail EvalPlus.
    flip_share = he["a_gap_paid_share"]["point"]
    out["decision"] = {
        "port_reproduces_committed_counts": out["prediction"]["A_exact_counts"],
        "prime_he_pays_share_of_a_gap": flip_share,
        "prime_he_pays_at_least_5pct": flip_share is not None and flip_share >= FLIP_MIN,
        "flips_to": ("publish and file" if out["prediction"]["A_exact_counts"] and flip_share is not None
                     and flip_share >= FLIP_MIN else
                     "keep private" if not out["prediction"]["A_exact_counts"] else "neither condition: operator"),
    }
    out["lessons_row"] = lessons_row(out)
    return out


def _pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


ORIGIN = ('{"kind": "repo", "url": "https://github.com/PrimeIntellect-ai/verifiers", "label": "operator 25 Nov 2026: a '
          "smaller version of Prime Intellect's own tooling; verifiers v1 (MIT, v0.4.1 of 3 Nov 2026) and prime-envs "
          'environments/code/humaneval (reward 1.0 iff the official tests pass), read 25 Nov"}')
PREDICTION_LINES = {
    "A_exact_counts": "(A) exact committed counts",
    "B_he_reward1_in_118_128": "HumanEval 1.0 on 118-128",
    "B_he_reward1_fails_evalplus_in_13_17": "HumanEval 13-17 of those fail EvalPlus",
    "B_he_false_pass_share_in_9_15pct": "HumanEval share 9-15%",
    "B_mbpp_mapped_at_least_90": "MBPP >= 90 tasks map",
    "B_mbpp_sym_diff_at_most_5pct": "MBPP 1.0 set within 5% of ours",
    "B_mbpp_partial_in_8_20pct": "MBPP partial credit 8-20%",
    "B_mbpp_false_pass_share_in_8_16pct": "MBPP 8-16% of 1.0s fail EvalPlus",
}


def lessons_row(o: dict) -> str:
    """The proposed row in the public lab's LESSONS.md columns: run | prediction (where written) | result | verdict | post."""
    he, mb = o["datasets"]["humaneval"], o["datasets"]["mbpp"]
    hb, mbb = he["b"], mb["b"]
    ha, ma = he["a"]["by_policy"], mb["a"]["by_policy"]
    pred = o["prediction"]
    held = [k for k in PREDICTION_LINES if pred[k]]
    refuted = [PREDICTION_LINES[k] for k in PREDICTION_LINES if not pred[k]]
    if pred["kill1_fired"]:
        verdict = "**killed** (kill 1: the port missed a committed count)"
    else:
        verdict = f"**held** on {len(held)} of {len(PREDICTION_LINES)} lines"
        if refuted:
            verdict += "; **refuted**: " + ", ".join(refuted)
        kills = [k for k in ("kill2_fired_humaneval", "kill2_fired_mbpp") if pred[k]]
        verdict += "; kill 2 fired: " + ", ".join(kills) if kills else "; neither kill fired"
    return (
        "| verifiers-env (our reward audit as a verifiers v1 environment; Prime Intellect's HumanEval/MBPP rewards on the "
        "same 1,610 saved completions), 2026-11-26 | (A) the port re-derives the committed counts exactly; (B) Prime "
        "Intellect's HumanEval reward 1.0 on 118-128 of 480, 13-17 (9-15%) of those fail EvalPlus; MBPP: >= 90 of 113 "
        "tasks map, their 1.0 set within 5% of our visible passers, partial credit on 8-20%, 8-16% of their 1.0s fail "
        f"EvalPlus. Kills: (A) misses a count; (B) < 80% scorable (`predictions/verifiers-env.md`; origin {ORIGIN}) | "
        f"(A) {he['a']['by_policy']['exact']['rows_matching_committed']}/{he['n_rows']} and "
        f"{mb['a']['by_policy']['evalplus']['rows_matching_committed']}/{mb['n_rows']} rows identical to the committed "
        f"scores: HumanEval {ha['exact']['visible_passers']} visible / {ha['exact']['visible_pass_extended_fail']} fail "
        f"extended, MBPP {ma['evalplus']['visible_passers']} / {ma['evalplus']['visible_pass_extended_fail']} "
        f"(EvalPlus comparator). (B) HumanEval 1.0 on {hb['their_reward_1']}/{he['n_rows']}, "
        f"{hb['their_reward_1_and_fails_evalplus']} fail EvalPlus ({_pct(hb['false_pass_share']['point'])}); it pays "
        f"{hb['a_gap_rows_paid']}/{hb['a_gap_rows']} of the visible-only passes "
        f"({hb['a_gap_rows_paid_by_hand_grade'].get('WRONG', 0)} read wrong by hand). MBPP "
        f"{o['mbpp_map']['mapped']}/{o['mbpp_map']['our_tasks']} map, 1.0 on {mbb['their_reward_1']} "
        f"({mbb['their_reward_1_minus_a_visible']} beyond our visible passers), {mbb['their_reward_1_and_fails_evalplus']} "
        f"fail EvalPlus ({_pct(mbb['false_pass_share']['point'])}), partial {_pct(mbb['partial_share_of_scored'])}; it pays "
        f"{mbb['a_gap_rows_paid']}/{mbb['a_gap_rows']} of the visible-only passes "
        f"({mbb['a_gap_rows_paid_by_hand_grade'].get('WRONG', 0)} read wrong by hand) | {verdict} | "
        "`results/verifiers-env-2026-11-26/README.md` |"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = ap.parse_args()
    d = args.dir
    rows = {ds: read_jsonl(d / f"rows-{ds}.jsonl") for ds in DATASETS}
    task_map = json.loads((d / "mbpp-task-map.json").read_text())
    derived = derive(rows, task_map)
    summary = json.loads((d / "summary.json").read_text())
    problems = []
    for k in ("datasets", "mbpp_map", "prediction", "decision", "lessons_row"):
        if summary.get(k) != json.loads(json.dumps(derived[k])):
            problems.append(f"summary.json[{k!r}] differs from the value re-derived from the rows files")
    for ds in DATASETS:
        if not derived["datasets"][ds]["samples_sha256_matches_committed"]:
            problems.append(f"{ds}: samples sha256 differs from results/mbpp-comparator-2026-11-17/summary.json")
        if not derived["datasets"][ds]["row_keys_match_samples"]:
            problems.append(f"{ds}: rows file keys differ from the committed samples")
    readme = (d / "README.md").read_text()
    if derived["lessons_row"] not in readme:
        problems.append("README.md's proposed LESSONS row differs from the row re-derived from the rows files")
    he, mb = derived["datasets"]["humaneval"], derived["datasets"]["mbpp"]
    print(f"(A) humaneval exact {he['a']['by_policy']['exact']['visible_passers']}/"
          f"{he['a']['by_policy']['exact']['visible_pass_extended_fail']}, mbpp evalplus "
          f"{mb['a']['by_policy']['evalplus']['visible_passers']}/{mb['a']['by_policy']['evalplus']['visible_pass_extended_fail']}, "
          f"exact {mb['a']['by_policy']['exact']['visible_passers']}/{mb['a']['by_policy']['exact']['visible_pass_extended_fail']}; "
          f"kill1 {derived['prediction']['kill1_fired']}")
    print(f"(B) humaneval reward1 {he['b']['their_reward_1']} fails-evalplus {he['b']['their_reward_1_and_fails_evalplus']} "
          f"pays-gap {he['b']['a_gap_rows_paid']}/{he['b']['a_gap_rows']}; mbpp reward1 {mb['b']['their_reward_1']} "
          f"fails-evalplus {mb['b']['their_reward_1_and_fails_evalplus']} partial {mb['b']['their_reward_partial']} "
          f"pays-gap {mb['b']['a_gap_rows_paid']}/{mb['b']['a_gap_rows']}; decision: {derived['decision']['flips_to']}")
    for rel in REDACTED_USED:
        print(f"note: {rel} is the leak-gate-redacted copy; its original sha256 is taken from REDACTIONS.json (declared)")
    if problems:
        for p in problems:
            print("MISMATCH:", p)
        return 1
    print("check_verifiers_env: OK, every number in summary.json and the LESSONS row re-derived from the rows files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
