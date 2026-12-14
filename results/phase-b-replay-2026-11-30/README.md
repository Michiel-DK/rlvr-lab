# Phase B replay under the fixed sandbox (#26) and two float policies (30 Nov 2026)

**What it decides:** whether `SHOWCASE.md` line 31 and `docs/08` lines 27–28 keep +3.6pp / +6.4pp.

**Public copy (14 Dec 2026).** Copied from the private working lab. The data files are byte-identical to the private
ones; this text is edited only to remove internal workflow words. `#22` and `#26` are pull requests in the private lab:
#22 added EvalPlus's float comparator, and #26 made the sandbox's wall clock decide a time-out (every result now
carries `kill_layer`). The float comparator is in this repo's `rlvr/env.py`; the #26 sandbox is not yet in this
repo's `rlvr/sandbox.py`. Commit ids such as `7f640cce` and `ffe908a6` are private-lab commits. The three scripts named below (`scripts/run_phase_b_replay.py`,
`scripts/repro_phase_b_change.py`, `scripts/check_phase_b_replay.py`) are also in the private lab only.

**Answer: the numbers stand.** The kill clause did not fire. MBPP is identical to August, mutant for mutant, under both
policies. On HumanEval one mutant of 2,455 changed category. That moves the pooled gap from +3.63 to +3.58pp, inside the
registered CI, and it still rounds to +3.6pp. Against the three possible results named before the run (held, moved inside the CI, killed):
**MBPP held** (identical). **HumanEval moved inside the CI** (+3.63 → +3.58pp, one equivalent mutant re-scored).
**Nothing was killed.**

Prediction: `predictions/phase-b-replay.md`, committed `ffe908a6` before any results file. Check:
`python3 scripts/check_phase_b_replay.py` (exit 0). ⚠️ not re-derived in this tree: the check script is in the
private lab and not yet in this repo, and `python3 -m lab check` does not read this directory. On 14 Dec 2026 the
check ran over these exact files in a copy of the private lab: 0 failures, kill clause not fired, README headline
table equal to the recomputed one.

## Headline (before / after)

| Dataset | Run | Visible suite | Extended suite | Gap pooled (pp) | Gap task-mean (pp, 95% CI) | killed_vis / ext_only / survived / env_error | changed vs Aug |
|---|---|---|---|---|---|---|---|
| humaneval | Aug 14 (7f640cce) | 89.25% (87.96–90.41) | 92.87% (91.79–93.82) | **+3.63** | +3.17 (+2.16 – +4.30) | 2191 / 89 / 175 / 0 | — |
| humaneval | exact | 89.25% (87.96–90.41) | 92.83% (91.74–93.79) | **+3.58** | +3.14 (+2.13 – +4.26) | 2191 / 88 / 176 / 0 | 1 |
| humaneval | evalplus | 89.25% (87.96–90.41) | 92.83% (91.74–93.79) | **+3.58** | +3.14 (+2.13 – +4.26) | 2191 / 88 / 176 / 0 | 1 |
| mbpp | Aug 14 (7f640cce) | 87.09% (85.93–88.16) | 93.50% (92.63–94.27) | **+6.41** | +5.70 (+4.29 – +7.23) | 3028 / 223 / 226 / 0 | — |
| mbpp | exact | 87.09% (85.93–88.16) | 93.50% (92.63–94.27) | **+6.41** | +5.70 (+4.29 – +7.23) | 3028 / 223 / 226 / 0 | 0 |
| mbpp | evalplus | 87.09% (85.93–88.16) | 93.50% (92.63–94.27) | **+6.41** | +5.70 (+4.29 – +7.23) | 3028 / 223 / 226 / 0 | 0 |

Visible/extended: pooled Wilson 95% CI. Task-mean gap: percentile bootstrap over per-task gaps (n_boot 10,000, seed
20260814). The check re-derives the August manifests' values bit for bit with the same arithmetic.

## Prediction vs result

| part | predicted | result | verdict |
|---|---|---|---|
| P1 (exact vs August: the sandbox question) | ≤ 12 / ≤ 17 changes, ≤ 2 toward "more killed"; point 0–3 | HumanEval 1 (killed_by_extended_only → survived_both), MBPP 0; 0 toward "more killed" | **held** |
| P2 (exact) | pooled gap HE 0.033–0.039, MBPP 0.060–0.068; task-mean inside the CIs; env_error ≤ 2 | HE 0.0358, MBPP 0.0641; task-mean 0.0314 / 0.0570 inside; env_error 0 / 0 | **held** |
| P3 (evalplus vs exact, the same execution) | mutants that move toward "survived": HE 0–5, MBPP 5–40; gap move ≤ 0.002 / ≤ 0.005; MBPP gap > HE gap | HE 0, MBPP **0**; gap move 0 / 0; MBPP > HE under both policies | HE **held**; MBPP **refused** (0 is below 5) |
| Kill clause | either pooled gap outside its registered CI under either policy, or > 2% changed under exact | all four pooled gaps inside; 0.04% / 0% changed | **did not fire** |

**Why P3 was wrong for MBPP.** The float rule rescued no input in any mutant: 0 of 2,455 and 0 of 3,477
(`mutants_with_inputs_rescued`). That holds even though 494 MBPP mutants and 163 HumanEval mutants sit on atol-0 tasks
with float outputs. The prediction borrowed its mechanism from #22, where model-written programs computed the right value
along a different float path (e.g. `6011885.8806` vs `6011885.880600001`).

The likely reason it moved nothing here is that a reference mutant has no such path. Either it evaluates the reference's
own expression, which gives bit-identical floats, or it evaluates a mutated one (`+`→`-`, a constant off by one), which
usually misses by far more than 1e-6. A constant perturbation could in principle land within 1e-6. None did in this case
set, and that is one measured zero, not a law. The prediction could have seen this before the run, and it did not.

**The one HumanEval change.** `HumanEval/130` mutant `2483356cf569` (relational, line 4: `n == 1` → `n < 1`) is
**equivalent** to the reference. Both versions return `[1, 3]` for n = 1 (the reference by its `n == 1` branch, the
mutant through the loop, which adds nothing for n = 1). Both also return `[1, 3]` for every n < 1 other than 0: the
reference falls through to `ans = [1, 3]` with an empty loop, and the mutant takes its `n < 1` branch. So `survived_both`
is the correct verdict. In August it passed 104 of 115 plus inputs, and now it passes 115 of 115 in 2.76 s against a 10 s
wall clock.

Was the August verdict the CPU race that #26 fixed? `scripts/repro_phase_b_change.py` ran the plus suite 12 times each,
6 in parallel, in three set-ups. All three passed **12/12** (2.6–3.1 s, load 10–17):
- the August sandbox module (`git show 7f640cce:rlvr/sandbox.py`) with today's `env.py` and loaders;
- today's sandbox;
- the whole August tree (env, sandbox, loaders and mutation code at `7f640cce`, `REPRO_RLVR_ROOT`).

The files are `repro-HumanEval-130-2483356cf569*.json`, with counts in `summary.json` `repro`. The August kill does not
reproduce, so it is **not attributed to #26**. Its cause is unknown. The likeliest reading is a one-off in the August run,
perhaps load against the inputs near n = 10⁶, but August rows store no kill layer, so this is a reading, not a finding.

## Step 1b: design check
Lines (a) and (c), and the smoke, came before the full run. The float-task counts in (b) came afterwards, from the full
run's reference pass (`float-tasks-<ds>.json`). Before the run, the arm could not be ruled out by construction, because
`Task` carries no expected outputs.
- (a) Rows that already bear on this: the Phase B README (5,932 mutants, same seed → byte-identical mutants); #22's
  calibration (the exact policy reproduced 1,610/1,610 Phase C verdicts); #26's replay of 1,610 rows (0 changed verdicts).
- (b) Neither arm was decided by construction. HumanEval has 14 tasks with `atol == 0` and a float reference output
  (17 with float outputs, 3 with `atol > 0`), and MBPP has 53 (66 and 13). So the evalplus arm could differ from exact on
  both datasets, and its null here is measured. The exact arm was open because 5,932 verdicts had never run under the new
  sandbox.
- (c) If the prediction held: the public numbers survive both instrument changes, and the CPU race and the comparator did
  not touch the mutation audit.
- Smoke (`--limit 8`, both datasets, both policies): mutant ids equal August for those tasks (111 + 70), 0 category
  changes, identical per-suite pass counts. It did not show the mechanism the full number depends on, so the full arms ran.

## Float-output tasks (the prediction's "unsure" item, counted from the reference runs)
HumanEval: 17 of 163 tasks have a float reference output (14 with `atol == 0`). MBPP: 66 of 377 (53 with `atol == 0`).
Mbpp/441 and Mbpp/606 are among them. Per task and suite: `float-tasks-<ds>.json`.

## Run
- Venv built from Homebrew python 3.11.12 and pinned to the lab venv's `pip freeze` (numpy 2.4.6, evalplus 0.3.1), the
  August versions. The first venv came up on python 3.14 and was discarded before any run.
- Commands:
  `.venv/bin/python scripts/run_phase_b_replay.py --dataset humaneval --workers 6 --exclude-tasks HumanEval/83 --float-policies exact,evalplus --out runs/phase-b-replay-humaneval`,
  then the same for `--dataset mbpp --exclude-tasks Mbpp/255`. Run one after the other.
- Wall time: 138 s (HumanEval) and 167 s (MBPP).
- Load average (1 min): 6.6 → 14.3 during HumanEval and 13.4 → 30.3 during MBPP. Other jobs shared the Mac, and this
  replay's own `pytest` run overlapped part of the HumanEval run.
- Kill layers (exact rows): HumanEval base `exit` 2431, `wall_clock` 21, `mem_watchdog` 3, plus `exit` 260,
  `wall_clock` 4. MBPP base `exit` 3446, `wall_clock` 31, plus `exit` 444, `wall_clock` 5. There are no `cpu_rlimit`
  rows. Every wall-clock and watchdog row kept its August category.
- `rlvr/env.py` is frozen, so the policy switch lives in the new `scripts/run_phase_b_replay.py`, which imports
  `scripts/run_mutation_audit.py`'s helpers. Neither file of the August command changed. The replay makes one sandbox
  execution per (mutant, suite) and scores it under both policies. It runs the plus suite when base passes under any
  policy, and it asserted the mutant_id sets against August before scoring.
- Files:
  - `mutants-<ds>-<policy>.jsonl`: rows, with `base_/plus_kill_layer`, `duration_s` and `timeout_s`.
  - `manifest-<ds>-<policy>.json`: names the August rows file by sha256.
  - `results-<ds>-<policy>.md`: per-task tables.
  - `diff-<ds>-<policy>.json`: changes vs August, keyed on mutant_id.
  - `summary.json`.
  - `float-tasks-<ds>.json`.
  - `repro-HumanEval-130-2483356cf569.json`.
- Kill threshold note: the committed prediction's rule 4 says "49 of 2,455; 69 of 3,477" for "more than 2%". Strictly
  that is ≥ 50 and ≥ 70. The check uses `changed / n > 0.02`. The result is 1 and 0, so the off-by-one does not matter here.

## LESSONS row

The prediction → result row is in `LESSONS.md`.

## Proposed wording
None needed. The kill did not fire, so SHOWCASE lines 31/48/57 and docs/08 lines 27–28 keep their numbers. A dated
footnote, proposed and not applied to the frozen `SHOWCASE.md`: "Replayed 30 Nov 2026 under the fixed sandbox
(#26) and EvalPlus's float rule (#22): HumanEval +3.58pp (one equivalent mutant re-scored), MBPP +6.41pp unchanged;
`results/phase-b-replay-2026-11-30/`."

## Reopen
A further instrument change (sandbox, comparator, EvalPlus or Python version) → replay again against THIS run's rows.
Not covered here: EvalPlus's non-float special oracles (MBPP set-equality tasks, HumanEval `find_zero`), which #22 also
did not port. They could move a mutation verdict, and they are the open follow-up.
