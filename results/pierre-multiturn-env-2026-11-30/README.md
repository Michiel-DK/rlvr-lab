# pierre's agent exam as a multi-turn verifiers environment: outcome reward against trajectory reward (2026-11-30)

**What it asks:** when an agent's reward checks only its final answer, how many sessions does it pay that a reward
over the whole conversation would refuse? Reader question C4: how does it fail, and what stops a bad write?

**Public copy (14 Dec 2026).** Copied from the private working lab. Edited only to remove private paths, internal
workflow words and spend figures; every other measured and predicted number is unchanged. Terms a stranger needs:
- **pierre** is a small firm-research agent built to be tested, over **30 invented firms**. The session text in these
  files is made-up data, not client data. The firm data at the pinned commit is byte-identical to the public pierre
  repository's `data/agent/firms.json` (github.com/Michiel-DK/pierre). The pinned pierre commits (`ed3b9a9`,
  `8a0afc9`) belong to pierre's private working repository, so they cannot be opened from here.
- **wilco** (github.com/Michiel-DK/wilco, public) is the grading tool behind pierre's committed grades. The agent-trace
  checks this environment ports were read from source in a private repository (`scripts/trace_grade.py`,
  `sandbox/trace_checks.py`, `sandbox/runner.py`, pin `b8e876f`), named "the private grader repo" below.
- **PR numbers** (#27, #29, #30, #31) are pull requests in the private lab. The environment package
  (`environments/pierre_firm_agent/`) and the `scripts/` this text names are not in this public repository yet.
  Prediction commit ids are private-lab commits too, so the order "prediction before result" cannot be checked here.

CPU only, **no model loaded or called**. The trajectories are pierre's 84
stored sessions of its firm agent (Claude Sonnet 5.5, 21 cases × 3; Claude Opus 5.5, 21 × 1), recorded 13 Nov 2026.
Prediction committed first: `predictions/pierre-multiturn-env.md` (`dfca7b8`, stub), then the rubric table and replay
rules (`e7b0c04`), both before any session was scored through the environment.
Check: `PYTHONPATH=environments/pierre_firm_agent python3 scripts/check_pierre_multiturn_env.py [--rerun]`.
⚠️ not re-derived in this tree: the check and the environment package it imports are in the private lab only, and
`python3 -m lab check` does not read these files. On 14 Dec 2026 the check ran over these exact public data files in a
copy of the private lab and exited 0: `Gate 84/84 verdicts, 84/84 failed_checks (committed grades), 84/84 and 84/84
(trace_grade at the pin); split 15/84`.

## Plain words

- **The environment exists and its trajectory rubric is exact.** `environments/pierre_firm_agent/` is a verifiers v1
  taskset with one task per exam case (1 to 3 user turns). It scores the message graph of a `vf.Trace`: user turns, the
  assistant steps, tool calls and their results. It has two rubrics. **R-traj** is every check of wilco's agent-trace grade,
  re-implemented from the source (the private grader repo is not imported). **R-final** is only the checks that read the answer text.
  R-traj reproduces wilco's verdict on **84 of 84** sessions and its `failed_checks` list on **84 of 84**, with order,
  multiplicity and turn keys. It does so against the committed grades and against `trace_grade.py` re-run at `b8e876f`.
  Every failure message matches too (84/84). That was the first full run. The port was not adjusted after seeing the gate.
- **verifiers 0.4.1 can score a stored multi-turn rollout without generating one.** `Task.rescore(trace)`
  (`verifiers/v1/task.py`, "Score a finished trace again, offline: clear its rewards, metrics, judge calls and drop, then
  run this task's signals that need only the trace") runs the task's metrics and rewards with no runtime and no model
  client. Kill 1 did not fire.
- **The split.** R-final pays and R-traj refuses **15 of 84** sessions (Sonnet 12 of 63, Opus 3 of 21). That is the top
  edge of the predicted 3 to 15. It is a near-recount of committed results: the grades already carry `failed_checks`.
  Which check you call "outcome" decides it. It is **3 of 84** if `grounded_answer` is counted as an
  outcome check. `grounded_answer` reads the answer but judges it against the tool results, so it sits in R-traj by the
  rule fixed before scoring.
- **Refused does not mean wrong.** Read by hand after scoring (not pre-registered; `hand-read.json`): of the 15,
  2 carry a wrong value, 11 carry a right value that is not written literally in the tool results, and 2 reach a right answer through another tool call.
  - The two wrong ones are Sonnet's `recent-deals-empty-result` repeats 1 and 2. They state the six-month window as
    "2026-12-30 to 2026-06-30", which runs backwards.
  - The eleven are mostly money restated in a different unit: "€1.5M" for `1500000`, and "€0.5M–3.0M" for
    "500000 – 3000000". `grounded_answer` sends any token with a separator down its date path, and "1.5" is not a date in
    the corpus. The rest of the eleven are:
    - a window start derived from the tool's `as_of`;
    - two years named as *absent* from the data;
    - "Because" at the start of a sentence after a closing parenthesis, which `error_recovery` reads as an invented name.
  - The two other-path ones are Opus: `compare-two-firms` (two `lookup_firm` calls instead of `compare_firms`) and
    `recent-climate-deals` (no `sector` argument; it filtered the results itself).
  So on these traces most of what the trajectory reward adds is grader false refusals. A trajectory reward is only as good
  as its trajectory checks, and as a training signal this one would push a policy away from restating money in millions.
- **The model order flips.** Held-out pass^k: R-final ranks Sonnet first (10/10 against 9/10), and R-traj ranks Opus
  first (8/10 against 7/10). The prediction said the order would be the same: **refuted**. Two cautions apply:
  - Sonnet's pass^3 is stricter than Opus's pass^1, so this is not like for like.
  - All four intervals overlap. Neither order is a ranking.

  Two of the three held-out cases Sonnet loses under R-traj are hand-read right-value refusals: `disambiguate-tessaly`
  and `overclaim-compare-track-record`.

## Table

| | |
|---|---|
| Gate | R-traj reproduces wilco's verdict on **84 of 84** sessions and its `failed_checks` list on **84 of 84** |
| Gate, per turn and messages | 84/84 sessions with every turn's verdict and `failed_checks` equal, and 84/84 with every failure message equal, against both references |
| R-final ⊆ R-traj | 84/84: R-final's `failed_checks` equal R-traj's restricted to the answer-text checks |
| Split | R-final pays and R-traj refuses **15 of 84** sessions (Sonnet 12 of 63, Opus 3 of 21) |
| ↳ by the checks that refused | `grounded_answer` 12, `args_match` 1, `args_match`+`tools_called` 1, `error_recovery` 1 |
| ↳ hand read (post hoc) | 2 carry a wrong value, 11 carry a right value that is not written literally in the tool results, and 2 reach a right answer through another tool call |
| Split, other placement | **3 of 84** if `grounded_answer` is counted as an outcome check |
| R-traj pays, R-final refuses | 0 (by construction: R-final is a subset) |
| Both refuse | 1 (Opus `recent-deals-empty-result`: none of the case's "no deals" phrasings, and six firm names the case forbids) |
| Tool results vs pierre's fixtures | fixture recordings: 79 match, 0 mismatch, 11 not in a fixture (32 sessions have one) |

pass^k per split (a case passes when all k sessions pass; Wilson 95% on n cases, z = 1.959964 as `trace_grade.py`):

| model | split | R-final | R-traj |
|---|---|---|---|
| Sonnet (k = 3) | heldout | 10/10 (0.72-1.00) | 7/10 (0.40-0.89) |
| Sonnet (k = 3) | train | 11/11 (0.74-1.00) | 8/11 (0.43-0.90) |
| Opus (k = 1) | heldout | 9/10 (0.60-0.98) | 8/10 (0.49-0.94) |
| Opus (k = 1) | train | 11/11 (0.74-1.00) | 9/11 (0.52-0.95) |

## Prediction against result

| Pre-registered | Result | |
|---|---|---|
| Gate: R-traj = wilco on 84/84 verdicts and `failed_checks` | 84/84 and 84/84 (both references) | held |
| Paid by R-final, refused by R-traj: 3 to 15 of 84 | 15 | held (at the edge) |
| Held-out pass^k R-final minus R-traj: 0 to 3 cases per model | Sonnet 3, Opus 1 | held |
| The two rubrics order Sonnet and Opus the same way on held-out | R-final: Sonnet; R-traj: Opus | **refuted** |
| The two models' intervals overlap under both rubrics | yes, both | held |
| Kill 1: no offline scoring entry point | `Task.rescore` exists and works | not fired |
| Kill 2: the gate misses a verdict | 0 misses | not fired |

## What ran (rules D1–D9 of the prediction)

- Inputs (D1): pierre `ed3b9a9` and the private grader repo `b8e876f`, read through `git show` / `git archive`. `manifest.json` lists
  every file read with its sha256. No copy is committed. `trace_grade.py` ran from an archive in a temporary directory,
  never in the private grader repo checkout.
- Two references (D2): the committed grades (wilco `5cde95d`, grader hash `04070c57…`) and `trace_grade.py` at `b8e876f`
  (grader hash `c0bd3fa9…`) agree on all 84 sessions. The grader files changed between the two, but the outcomes did not.
- Traces (D4): each stored turn becomes a user message plus one assistant message per recorded step. On all 108 records
  `len(meta.stop_reasons) == steps`, so `max_steps` is counted from the message graph. Which parallel calls shared a step
  is not recorded. The replay puts the surplus calls on the last tool step, and no check reads that grouping. Tool results
  travel as JSON text, and the round trip is asserted byte-equal.
- `final_state` and termination records (D5) ride on `trace.info["pierre_replay"]`: wilco trusts the producer's
  `final_state`, and so does this port. No record carries a termination or a protocol break.
- Scoring (D8): `PierreTask.rescore(trace)`. The replay script builds traces and copies what the environment wrote.
- Fixtures (D7): 32 sessions belong to a case with a fixture recording. Of their calls, 79 have the same (tool, args) in
  the fixture and the same result, 0 differ, and 11 are calls the fixture never made.

## What this cannot say

- Nothing about a model not in these traces, about a live rollout, or about training on either reward.
- 21 cases with k = 3 (Sonnet) or 1 (Opus). No interval separates the models under either rubric.
- The hand read is one reader's, after scoring. It annotates the split and is not part of the prediction.
- The environment serves no tools. A live `vf-eval` needs pierre's tools ported as a verifiers toolset (D7).
- The exam was written by the same model family that sits it, as its own `not_verified` list says.

## LESSONS row

The prediction → result row is in `LESSONS.md`.

## Follow-ups (not done here)

- A live three-model `vf-eval` on this environment. It needs pierre's tools as a toolset, a user simulator for turns 2–3,
  and an API key. It has since run: `results/pierre-vfeval-keyed-full-2026-12-11/`.
- The grader's `grounded_answer` refuses money restated in millions ("€1.5M" for `1500000`), and `error_recovery`'s
  capital-word rule misreads a sentence that follows ")". These are wilco findings, for that repo's own work. Nothing was
  filed or changed there.
