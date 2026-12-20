"""check-pays readout: re-derives every table cell from the runner's JSONL rows (predictions/check-pays.md).

    python3 scripts/check_check_pays.py results/check-pays/*.jsonl [--json out.json] [--expect expected.json]
    python3 scripts/check_check_pays.py                     # the same, over results/check-pays/*.jsonl

Per model file: arms (a)-(d) on the tasks whose rows are complete for every arm (paired); extended pass rate per arm;
paired differences with a percentile-bootstrap 95% CI over tasks; silent errors per arm (final answer fails the extended
tests and the arm did not flag it); flagged failures; cost per solved task in tokens, dollars and minutes. Strength axis =
arm (a) extended pass rate. It also scores the prediction rows, the ceiling rule and the end-the-direction rule.

Exit 0 when every file parses and every number re-derives (and, with --expect, equals the expected numbers); exit 1
otherwise. Called with no file it reads results/check-pays/*.jsonl.

Public copy (17 Dec 2026): the spend fields (usd, prices) are removed from the committed rows, so the dollar columns
read 0.0 here; the other columns re-derive from the rows as published.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from rlvr.metrics import bootstrap_ci  # noqa: E402
from check_pays_order import task_order  # noqa: E402  (the order the runner used; --limit and the ceiling rule take its prefix)

ARMS = ("a", "b", "c", "d")
DIFFS = (("c", "a"), ("d", "a"), ("b", "a"), ("d", "c"), ("c", "b"), ("d", "b"))
BOOT_SEED = 20261211
N_BOOT = 10_000
DEFAULT_DIR = REPO_ROOT / "results" / "check-pays"
PREDICTED = {  # predictions/check-pays.md, scope 1 numbers unchanged; keyed by a substring of the builder model
    "4b": {"c-a": (6, 12)},
    "9b": {"c-a": (3, 8)},
    "haiku": {"c-a": (0, 4)},
}
D_MINUS_C = (-3, 3)
CEILING_N, CEILING_RATE = 40, 0.90
KILL_UPPER = 6.0


class CheckError(Exception):
    pass


def load(path: Path) -> tuple[list[dict], dict[tuple[str, str], dict]]:
    metas, calls = [], {}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("kind") == "meta":
            metas.append(r)
            continue
        key = (r["task_id"], r["kind"])
        if key in calls:
            raise CheckError(f"{path}:{n}: duplicate row {key} (a resumed run must never repeat a call)")
        calls[key] = r
    return metas, calls


def derive_task(t: str, calls: dict) -> dict | None:
    """Per-task arm outcomes, or None when a row an arm needs is missing (the task is then excluded from every arm)."""
    first = calls.get((t, "first"))
    critic = calls.get((t, "critic"))
    if first is None or critic is None:
        return None
    out = {"a": {"final": first["extended_pass"], "flag": False, "calls": [first]}}
    if first["visible_pass"]:
        if (t, "resample") in calls or (t, "retry_tests") in calls:
            raise CheckError(f"{t}: resample/retry_tests row on a task whose first answer passed the visible tests")
        out["b"] = {"final": first["extended_pass"], "flag": False, "calls": [first]}
        out["c"] = {"final": first["extended_pass"], "flag": False, "calls": [first]}
    else:
        rs, rt = calls.get((t, "resample")), calls.get((t, "retry_tests"))
        if rs is None or rt is None:
            return None
        out["b"] = {"final": rs["extended_pass"], "flag": True, "calls": [first, rs]}
        out["c"] = {"final": rt["extended_pass"], "flag": True, "calls": [first, rt]}
    if critic["verdict"] == "revise":
        rc = calls.get((t, "retry_critic"))
        if rc is None:
            return None
        out["d"] = {"final": rc["extended_pass"], "flag": True, "calls": [first, critic, rc]}
    else:
        if (t, "retry_critic") in calls:
            raise CheckError(f"{t}: retry_critic row without a REVISE verdict (the critic cannot halt or force)")
        out["d"] = {"final": first["extended_pass"], "flag": False, "calls": [first, critic]}
    return out


def _ci(values: list[float]) -> tuple[float, float]:
    if len(values) < 2:
        return (float("nan"), float("nan"))
    return bootstrap_ci(values, n_boot=N_BOOT, seed=BOOT_SEED)


def _pts(x: float) -> float:
    return round(100.0 * x, 2)


def summarize(path: Path) -> dict:
    metas, calls = load(path)
    if not metas:
        raise CheckError(f"{path}: no meta row")
    model = metas[0]["builder"]["model"]
    for m in metas:
        if m["builder"]["model"] != model or m["base_seed"] != metas[0]["base_seed"] \
                or m.get("builder_temperature") != metas[0].get("builder_temperature") \
                or m["critic_model"] != metas[0]["critic_model"]:
            raise CheckError(f"{path}: meta rows disagree on model/seed/temperature/critic across invocations")
    order = []
    for (t, k) in calls:
        if k == "first" and t not in order:
            order.append(t)
    order = task_order(order)
    per = {}
    incomplete = []
    for t in order:
        d = derive_task(t, calls)
        if d is None:
            incomplete.append(t)
        else:
            per[t] = d
    tasks = list(per)
    n = len(tasks)
    res: dict = {"file": str(path), "model": model, "n_complete": n, "n_incomplete": len(incomplete),
                 "incomplete": incomplete, "arms": {}, "diffs": {}}
    # Ceiling rule: arm (a) needs only the first answer, so it is read from the first rows directly (the Haiku lane
    # checks it after `--limit 40 --stage builder`, before any critic row exists).
    head = order[:CEILING_N]
    a_head = sum(1 for t in head if calls[(t, "first")]["extended_pass"])
    res["ceiling"] = {"n": len(head), "a_rate_pts": _pts(a_head / len(head)) if head else None,
                      "fires": len(head) == CEILING_N and a_head / CEILING_N > CEILING_RATE}
    if n == 0:
        return res
    for arm in ARMS:
        finals = [1.0 if per[t][arm]["final"] else 0.0 for t in tasks]
        silent = sum(1 for t in tasks if not per[t][arm]["final"] and not per[t][arm]["flag"])
        flagged_fail = sum(1 for t in tasks if not per[t][arm]["final"] and per[t][arm]["flag"])
        flagged = sum(1 for t in tasks if per[t][arm]["flag"])
        solved = int(sum(finals))
        tok = sum(c["tokens_in"] + c["tokens_out"] for t in tasks for c in per[t][arm]["calls"])
        usd = sum(c.get("usd", 0.0) for t in tasks for c in per[t][arm]["calls"])
        secs = sum(c["seconds"] for t in tasks for c in per[t][arm]["calls"])
        res["arms"][arm] = {
            "solved": solved, "pass_rate_pts": _pts(solved / n), "silent_errors": silent,
            "silent_error_rate_pts": _pts(silent / n), "flagged": flagged, "flagged_failures": flagged_fail,
            "tokens": tok, "usd": round(usd, 6), "minutes": round(secs / 60.0, 4),
            "tokens_per_solved": round(tok / solved, 2) if solved else None,
            "usd_per_solved": round(usd / solved, 6) if solved else None,
            "minutes_per_solved": round(secs / 60.0 / solved, 4) if solved else None,
        }
    for x, y in DIFFS:
        vals = [float(per[t][x]["final"]) - float(per[t][y]["final"]) for t in tasks]
        lo, hi = _ci(vals)
        res["diffs"][f"{x}-{y}"] = {"pts": _pts(sum(vals) / n), "ci95_pts": [_pts(lo), _pts(hi)] if not math.isnan(lo) else None}
    res["strength_pts"] = res["arms"]["a"]["pass_rate_pts"]
    res["verdicts"] = score_prediction(model, res)
    return res


def score_prediction(model: str, res: dict) -> dict:
    d = res["diffs"]
    v: dict = {}
    key = next((k for k in PREDICTED if k in model.lower()), None)
    if key:
        lo, hi = PREDICTED[key]["c-a"]
        v["c-a_in_range"] = lo <= d["c-a"]["pts"] <= hi
        v["c-a_range"] = [lo, hi]
    v["d-c_in_range"] = D_MINUS_C[0] <= d["d-c"]["pts"] <= D_MINUS_C[1]
    ca, ba = d["c-a"]["pts"], d["b-a"]["pts"]
    v["b_takes_half"] = (ba >= 0.5 * ca) if ca > 0 else None
    ci_ca, ci_da = d["c-a"]["ci95_pts"], d["d-a"]["ci95_pts"]
    v["kill_upper_under_6"] = bool(ci_ca and ci_da and ci_ca[1] < KILL_UPPER and ci_da[1] < KILL_UPPER)
    v["kill_neither_beats_b"] = d["c-b"]["pts"] <= 0 and d["d-b"]["pts"] <= 0
    v["kill_fires"] = (key == "4b") and (v["kill_upper_under_6"] or v["kill_neither_beats_b"])
    return v


def render(results: list[dict]) -> str:
    out = []
    for r in sorted(results, key=lambda r: r.get("strength_pts", 0)):
        out.append(f"## {r['model']}  n={r['n_complete']} complete ({r['n_incomplete']} incomplete)  strength (a) = {r.get('strength_pts')}")
        c = r["ceiling"]
        out.append(f"ceiling (first {c['n']} in order): a = {c['a_rate_pts']}%, fires={c['fires']}")
        if not r["arms"]:
            continue
        out.append("| arm | pass % | silent errors | flagged failures | tokens/solved | $/solved | min/solved |")
        out.append("|---|---|---|---|---|---|---|")
        for a in ARMS:
            x = r["arms"][a]
            out.append(f"| {a} | {x['pass_rate_pts']} | {x['silent_errors']} | {x['flagged_failures']} | "
                       f"{x['tokens_per_solved']} | {x['usd_per_solved']} | {x['minutes_per_solved']} |")
        out.append("| diff | points | 95% CI |")
        out.append("|---|---|---|")
        for k, x in r["diffs"].items():
            out.append(f"| {k} | {x['pts']} | {x['ci95_pts']} |")
        out.append(f"verdicts: {json.dumps(r['verdicts'], sort_keys=True)}")
        out.append("")
    return "\n".join(out)


def _compare(got, want, path="") -> list[str]:
    errs = []
    if isinstance(want, dict):
        for k, v in want.items():
            if not isinstance(got, dict) or k not in got:
                errs.append(f"{path}.{k}: missing")
            else:
                errs += _compare(got[k], v, f"{path}.{k}")
    elif isinstance(want, float) and isinstance(got, (int, float)):
        if abs(got - want) > 1e-6:
            errs.append(f"{path}: got {got}, expected {want}")
    elif got != want:
        errs.append(f"{path}: got {got!r}, expected {want!r}")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--expect", type=Path, default=None, help="committed expected numbers (subset match)")
    a = ap.parse_args(argv)
    files = [Path(f) for pat in a.files for f in sorted(glob.glob(pat))] if a.files else sorted(DEFAULT_DIR.glob("*.jsonl"))
    expect = a.expect
    if not files:
        print("check_check_pays: FAIL no input files")
        return 1
    try:
        results = [summarize(f) for f in files]
    except CheckError as e:
        print(f"check_check_pays: FAIL {e}")
        return 1
    print(render(results))
    if a.json:
        a.json.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    if expect:
        want = json.loads(expect.read_text())
        got = {Path(r["file"]).name: r for r in results}
        errs = _compare(got, want)
        if errs:
            print("check_check_pays: FAIL expected numbers differ:\n  " + "\n  ".join(errs))
            return 1
        print(f"check_check_pays: OK. {len(results)} file(s) re-derived and equal {expect.relative_to(REPO_ROOT) if expect.is_relative_to(REPO_ROOT) else expect}")
    else:
        print(f"check_check_pays: OK. {len(results)} file(s) re-derived from their rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
