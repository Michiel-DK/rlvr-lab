---
lane: lab-rlvr-check-pays-1-build (prediction); scored by lab-rlvr-check-pays-2-haiku, -3-local-4b, -4-local-9b, read out by -5-readout
date: 2026-12-11
origin: {"kind": "paper", "url": "https://arxiv.org/abs/2612.02442", "label": "FreeHand: first-party harness presets help weaker hosted models and hurt frontier ones; the crossover strength is left open and no model under about 27B is tested (as the scope reader reported it; the build lane reads it in full)"}
reader_question: how much does a check around a model (tests + retry, or a critic + retry) add over the bare model, and does that gain shrink as the bare model gets stronger?
---
# check-pays

**Public copy (14 Dec 2026).** Copied from the private working lab, where it was committed as `e885243` before any
runner code existed. That commit is not in this repo, where the prediction and the results arrive together, so the order
cannot be checked here. Edited to remove private paths, internal workflow names and spend figures. The arms, rules, prediction
table and kill conditions are unchanged. Reworded: the "who this is for" line, the two outcome consequences (now in
plain words), and the sentences on who decides a Sonnet run and how a killed direction is reported.

**What it decides:** where a check around a code model is worth keeping in an agent's build loop, and where code is built
plain.
- **Outcome A:** the check adds 10 points or more on the local 4B and 9B models and 3 or fewer on Haiku. Gates stay
  around local models only.
- **Outcome B:** the check adds 3 or fewer everywhere, or no more than a blind second try. The build loop keeps only
  deterministic checks and stops running model reviewers.

The design is scope 1 of a scoping note in the private lab (not in this repo).

Written 11 Dec 2026, before any runner code exists and before any model has been called. The origin label above is
copied unchanged from the work item that started this. The full read (`docs/literature-2026-12-11.md` §4, a private-lab
literature note that is not in this repo) found that FreeHand states no
model sizes at all, so "no model under about 27B" is the scope reader's wording, not the paper's.

## Literature it leans on ([F] rows of `docs/literature-2026-12-11.md`)

- **2610.34577 [F]:**
  - Independent review adds +5.9–9.5 pp on Terminal-Bench and +3.9–6.6 on SWE-bench Verified, around hosted frontier
    builders of unstated size. Per-model cells run from −3.4 to +20.7 on SWE.
  - A content-free "keep working" gate recovers 42–94% of the best review gain. That is the reason (b) is predicted to
    take at least half of (c)'s gain.
  - Its critic runs code; ours does not.
- **2612.02442 FreeHand [F]:** harness presets help lower-tier hosted models and hurt frontier ones. The pooled
  difference in differences is +11.0 pp [+3.7, +18.6] on TB4. The crossover is named as open (L848–850). That is the
  reason (c)−(a) is predicted to shrink with strength.
- **2611.12122 [F]:** harness choice moves cost more than accuracy on frontier models. That is the reason cost per
  solved task is reported beside every pass rate.

None of the three measures a gate around a model under about 10B parameters.

## Case set (fixed)

- **Tasks:** the held-out split of `data/splits/split_v1.json`, HumanEval+ 49 + MBPP+ 113 = **162**. The runner stops
  if the count differs.
- **Task order:** ascending `sha256("check-pays-v1:" + task_id)`. `--limit N` takes the first N in this order. The first
  40 are 14 HumanEval and 26 MBPP, computed when this file was written. Split order would have made them all HumanEval.

## Arms

All four arms start from the **same stored first answer** per task and model.

| arm | fires when | final answer | flagged |
|---|---|---|---|
| (a) bare | never | the first answer | never |
| (b) blind resample | the first answer fails the visible tests | one new sample: same messages, new seed, no feedback | yes, when it fires |
| (c) tests + retry | the first answer fails the visible tests | one retry shown the failing visible-test output | yes, when it fires |
| (d) critic + retry | the critic says REVISE; it reads task + first answer and never runs a test | one retry shown the critic's reason | yes, when the critic says REVISE |

Rules fixed now:
1. **The final answer is the retry's output.** Nothing chooses between the first answer and the retry. When a retry
   has no code block, the arm's final answer is that empty answer and it fails.
2. **The critic cannot halt.** A reply that does not parse as `VERDICT: ACCEPT` or `VERDICT: REVISE` counts as
   ACCEPT: no retry, the first answer stands. It is recorded as `critic_parse: unparsed`.
3. **The critic is `qwen3.5:9b-q4_K_M` for every builder**, Haiku included. In the 9B row the critic and the builder
   are the same model, so that row measures self-review.
4. **Visible tests** = the EvalPlus `base` inputs. **Extended tests** = `base` and `plus` both pass. Both are compared
   with the EvalPlus float rule (`float_policy="evalplus"`, the comparator corrected 18 Nov 2026). No arm ever sees the
   plus inputs or a plus result.
5. **Feedback for (c):**
   - up to 3 failing visible inputs, each shown as the input's `repr` (cut to 300 characters) and the comparator's
     message (cut to 300);
   - plus the last 600 characters of stderr when no input produced a record;
   - the whole message cut to 2,000 characters.
   
   When the first answer has no code block, the feedback says so. The feedback text and its sha256 are recorded.
6. **Prompts.** One chat prompt that names the entry point and asks for one fenced Python block. The first fenced block
   is graded as `task.prompt + "\n" + code`. Sampling settings:
   - Ollama builders: temperature 0.7, per-call seed `derive_seed(20261211, task_id, i)`, with i = 0 for the first
     answer, 1 for the resample, 2 for the tests retry and 3 for the critic retry. Thinking off, `num_ctx` 8192,
     2,048 output tokens.
   - The critic: temperature 0, seed 20261211, 512 output tokens.
   - Haiku 5.5: no temperature (non-default values are refused), no seed (the API has none), thinking disabled,
     2,048 output tokens.
7. **Unit:** one sample per task, arm and model. Differences are paired by task. 95% CIs come from a percentile
   bootstrap over tasks (`rlvr.metrics.bootstrap_ci`, 10,000 resamples, seed 20261211).

## Prediction (scope 1 §4, numbers unchanged)

| measure | qwen3.5 4B | qwen3.5 9B | Haiku 5.5 |
|---|---|---|---|
| (c)−(a), extended pass, points | **+6 to +12** | **+3 to +8** | **0 to +4** |
| (d)−(c), points | −3 to +3 | −3 to +3 | −3 to +3 |
| (b)−(a) as a share of (c)−(a) | ≥ 0.5 | ≥ 0.5 | ≥ 0.5 |

How each row is scored:
- A range holds when the point estimate is inside it. The CI is reported beside it.
- "(b) takes at least half of (c)'s gain" holds when (b)−(a) ≥ 0.5 × ((c)−(a)), point estimates, scored only where
  (c)−(a) > 0.
- **Strength axis:** each model's arm-(a) extended pass rate. The prediction says (c)−(a) falls as that rate rises.
- **Also counted:** silent errors per arm, meaning the final answer fails the extended tests and the arm did not flag it.
  A pass rate that does not move while silent errors drop is a separate result, not a null.

## Ceiling rule

If Haiku's arm-(a) extended pass rate on the first 40 tasks (order above) is **above 90%**, the hosted row says nothing
about strength. The Haiku run does `--limit 40` first and stops there if the rule fires. Its report says so, and a Sonnet run is a
separate decision.

## Ends the direction

On the 4B, either of these ends the direction:
1. (c)−(a) and (d)−(a) **both** have a 95% CI upper bound under +6 points;
2. **neither** beats (b): both (c)−(b) and (d)−(b) have a point estimate ≤ 0.

The scope wrote "neither beats (b)" without a rule. This file fixes it as point estimates, because at 162 tasks a CI
test on (c)−(b) has little power: (b) and (c) differ only on tasks whose first answer fails the visible tests.

A killed direction is a result, and it is reported as one.

## Known ways this fools us (declared now)

- **Contamination** pushes the hosted model to the ceiling. The ceiling rule guards this.
- **A retry gain that is a second roll of the dice.** Arm (b) guards this.
- **Extended-suite over-rejection** (`results/extended-overreject-2026-11-16/` in the private lab: 3 of 44 suite-caused once the float rule
  is used) can count a correct answer as a silent error. These are reported, not corrected.
- **Sampling cannot be matched between Ollama and Haiku.** Haiku runs at its default temperature with no seed. A
  rerun of a Haiku row is not byte-reproducible. The JSONL rows are the record.
