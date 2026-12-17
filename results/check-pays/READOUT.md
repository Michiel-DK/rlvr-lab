# check-pays readout: three builders side by side, and the verdict on the prediction

**What it decides:** whether a check around a code model is worth keeping in an agent's build loop, or whether code is
built plain. Written 12 Dec 2026 from the committed rows; no model was called for the readout.

**Public copy (14 Dec 2026).** Copied from the private working lab. The spend column and the spend sentences are
removed; every other number is unchanged.

**Re-derive every number here:**

```sh
python3 scripts/check_check_pays.py results/check-pays/*.jsonl --json results/check-pays/summary.json
```

That command exits 0 and prints `check_check_pays: OK. 3 file(s) re-derived from their rows`. `summary.json` is its output.
The script and its task-order helper are in `scripts/` (see `README.md` here). In this public copy the dollars-per-solved
column reads 0.0, because the spend fields are removed; `summary.json` carries no spend fields either.
The question and the rules were committed in `predictions/check-pays.md` (P `e885243`) before any runner existed.

## What is missing

**No rows are missing.** All three files are complete: 162 of 162 tasks with all four arms each, and 0 incomplete.
The critic parsed every reply on all three (REVISE: Haiku 19, 4B 26, 9B 23; unparsed: 0). These run conditions were
declared by the runs and are not corrected here:
- **4B prompt cache.** The first 62 first answers were made with Ollama's prompt cache on. Arm (a) is 72.6% on those
  tasks and 58.0% on the other 100; for Haiku on the same split it is 85.5% and 81.0% (`qwen3.5-4b.NOTES.md`). The paired differences are within-task, but the 4B's place on the strength axis is uncertain.
- **Seeds do not reproduce.** Haiku has no seed. Ollama 0.40.22 does not reproduce a seeded answer. The rows are what
  was sampled once.
- **HumanEval/83** stays in the case set (its reference times out on the extended suite). It is a paired constant.
- **Sonnet** was not run. The ceiling rule did not fire (Haiku 87.5% on the first 40), so the prediction asks for none.

## The table

Extended pass rate of arm (a) is the strength axis. Differences are in points, paired by task, with 95% bootstrap CIs
(10,000 resamples over 162 tasks).

| model | (a) pass | (b)−(a) | (c)−(a) | (d)−(a) | (d)−(c) | (c)−(b) |
|---|---|---|---|---|---|---|
| qwen3.5 4B | 63.58% (103) | +6.79 [3.09, 11.11] | +5.56 [2.47, 9.26] | +3.09 [0.00, 6.17] | −2.47 [−6.79, 1.85] | −1.23 [−4.94, 2.47] |
| qwen3.5 9B | 70.37% (114) | +5.56 [2.47, 9.26] | +4.32 [1.85, 8.02] | +4.32 [1.23, 7.41] | 0.00 [−3.70, 3.09] | −1.23 [−4.94, 2.47] |
| Haiku 5.5 | 82.72% (134) | 0.00 [0.00, 0.00] | +2.47 [0.62, 4.94] | −0.62 [−1.85, 0.00] | −3.09 [−6.17, −0.62] | +2.47 [0.62, 4.94] |

Silent errors: the final answer fails the extended tests and the arm did not flag it.

| model | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| qwen3.5 4B | 59 | 21 | 21 | 37 |
| qwen3.5 9B | 48 | 15 | 15 | 28 |
| Haiku 5.5 | 28 | 17 | 17 | 23 |

Cost per solved task, arms (a) / (b) / (c) / (d):

| model | tokens | minutes |
|---|---|---|
| qwen3.5 4B | 695 / 861 / 1,120 / 1,925 | 0.19 / 0.25 / 0.27 / 0.41 |
| qwen3.5 9B | 556 / 661 / 886 / 1,426 | 0.27 / 0.32 / 0.39 / 0.45 |
| Haiku 5.5 | 453 / 499 / 524 / 1,093 | 0.022 / 0.025 / 0.025 / 0.119 |

Haiku's (d) minutes include the local 9B critic, so they mix API time and laptop GPU time.

## The prediction, line by line

| line | 4B | 9B | Haiku |
|---|---|---|---|
| (c)−(a) in range | **refused**: +5.56, range +6 to +12 | **held**: +4.32, range +3 to +8 | **held**: +2.47, range 0 to +4 |
| (d)−(c) in −3 to +3 | **held**: −2.47 | **held**: 0.00 | **refused**: −3.09 (CI excludes 0) |
| (b)−(a) ≥ 0.5 × (c)−(a) | **held**: 6.79 ≥ 2.78 | **held**: 5.56 ≥ 2.16 | **refused**: 0.00 < 1.24 |

- **Strength axis, described and not tested.** (c)−(a) falls as arm (a) rises: +5.56 at 63.6%, +4.32 at 70.4%, +2.47 at
  82.7%. This is the predicted direction. With three points and CIs that overlap, it is a description. The scope says
  the run is too small to test the size-by-check interaction, and it is not tested here.
  What shrinks most is the blind resample's gain: +6.79, then +5.56, then 0.00. The gain from feedback over a resample,
  (c)−(b), is −1.23 on both local models and +2.47 [0.62, 4.94] on Haiku. So the strongest model is the only one where
  the test feedback beat a second roll.
- **Ceiling rule:** does not fire (Haiku 87.5% on the first 40).
- **End-the-direction rule (4B only): fires on leg 2.** Neither check beats a blind resample on point estimates:
  (c)−(b) −1.23, (d)−(b) −3.70. Leg 1 does not fire, because (c)−(a)'s upper bound of 9.26 is not under 6.
  **The direction is killed.**
- **Silent errors.** This is the "also possible" outcome of the scope, and it is the largest effect in the run.
  - Arms (b) and (c) have the same silent errors on every model (21, 15, 17). That holds by construction: both fire on a
    visible-test failure and flag whenever they fire. What is left silent is the tasks whose first answer passed the
    visible tests and failed the extended ones.
  - The drop from (a), 59→21 on the 4B, 48→15 on the 9B and 28→17 on Haiku, is the visible tests used as a detector.
    It does not come from the retry.
  - The critic flags less and leaves more silent errors on all three models (37, 28, 23).

## Which outcome

**Outcome B**, in the scope's words: "3 or fewer at every strength, or no more than a blind second try".
- On both local models the check adds no more than a blind second try: (c)−(b) −1.23, (d)−(b) −3.70 and −1.23.
- On Haiku the check adds 3 or fewer: (c)−(a) +2.47, (d)−(a) −0.62.

**Not outcome A.** The local gains are +3 to +6, not 10 or more.

The scoping note says that under B an agent's build loop keeps only deterministic checks and stops running model
reviewers. This run supports the first half. Running the visible tests is the part that pays here: it is cheap and deterministic, and as
a flag it cuts unflagged wrong answers by 39–69%. The run does not measure the second half; see the limits below.

## What this run cannot tell

- **One task family.** These are short single-function Python tasks (HumanEval+ and MBPP+) with given tests. Model
  reviewers in an agent build loop read multi-file pull requests and run on hosted frontier models. That gate is not
  measured here.
- **Public tasks.** A hosted model may have seen them. The ceiling rule guards only the extreme case.
- **One critic.** It is qwen3.5 9B, cannot run code, and is the builder itself in the 9B row. A null (d) says nothing
  about a stronger critic, or about one that runs code (2610.34577's critic does).
- **One retry and one sample per task, arm and model.** Seeds do not reproduce.
- **The 4B cache split** above: arm (a) differs by 14.6 points between the 62 cache-on tasks and the other 100
  (re-counted from the `first` rows). The 4B's strength point is therefore soft.
- **The extended suite over-rejects** a few correct answers (3 of 44 suite-caused in a November audit in the private lab). These count
  as silent errors here and are not corrected.
