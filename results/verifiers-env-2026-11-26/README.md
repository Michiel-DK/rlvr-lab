# Our reward audit as a verifiers v1 environment, and Prime Intellect's HumanEval/MBPP rewards on the same 1,610 completions (2026-11-26)

**What this is:** this repo's reward audit run as a verifiers v1 environment (`environments/rlvr_codegen/`), and Prime
Intellect's HumanEval and MBPP rewards replayed on the same 1,610 saved completions. It answers one reader question: can I
rerun your evals myself? Everything needed to re-derive the numbers below is in this repo.

Lane `lab-rlvr-verifiers-env`. $0, CPU only, **no model loaded or called**. This is a grader audit of a public evaluation's reward,
made from saved completions. The completions are Qwen2.5-Coder-1.5B's, from Phase C. Prediction committed first:
`predictions/verifiers-env.md` (`9a933b2` in the private lab's history; that commit is not in this repo, where the prediction and
the results arrive in one commit, so the order cannot be checked here).
Check: `PYTHONPATH=. .venv/bin/python scripts/check_verifiers_env.py` re-derives every number below from `rows-*.jsonl`.

## Plain words

- **(A) The port is exact.** `environments/rlvr_codegen/` is a verifiers v1 taskset. Its reward is the visible
  (base) suite pass. The EvalPlus extended suite is a metric, and a metric cannot enter the reward. Fed the raw saved
  completions through real `vf.Trace`s, it gives every one of the 1,610 rows the same category, under both float
  comparators, as the committed `scripts/verifiers_env_inputs/mbpp-comparator-2026-11-17/` scores. Its own parser rebuilt the committed
  `truncated_completion` on 1,610 of 1,610 rows. That outcome was decided by construction, since the same
  `rlvr.env`/`rlvr.sandbox` code is imported unchanged. It is the port's gate, not a finding. The package itself is ecosystem conformance (docs/06, correction 3), not the result.
- **(B) Prime Intellect's HumanEval reward pays exactly what our visible suite pays.** It gives 1.0 on the same 123 of 480
  completions, and 15 of those fail EvalPlus (12.2%). It pays **all 15** of the visible-only passes. Read by hand on
  16 Nov, 14 of those 15 are wrong programs and 1 is an over-rejection by the suite (HumanEval/50#5).
- **(B) Prime Intellect's MBPP reward pays slightly more.** Its 1.0 set is our 163 visible passers plus 2:
  - Mbpp/85#9 rounds to 2 decimals, which their `rel_tol=0.001` asserts accept and EvalPlus's `atol=1e-4` rejects;
  - Mbpp/300#3 calls `math.factorial` without importing `math`, and their `test_imports` inject `import math`.

  So 165 completions get 1.0, and 23 of them fail EvalPlus (13.9%). It pays **all 21** of the visible-only passes under
  the EvalPlus comparator. By hand, 18 of those are wrong, 2 are over-rejected and 1 is unclear. Partial credit
  (0 < reward < 1) is rare, at 35 of 1,129 (3.1%), because MBPP shows 3 asserts. The prediction said 8–20%, so that
  line is **refuted**.

## Table

| | HumanEval (480) | MBPP (1,130) |
|---|---|---|
| (A) visible passers / of them failing extended, `exact` | 123 / 15 | 163 / 29 |
| (A) same, `evalplus` comparator | 123 / 15 | 163 / 21 |
| (A) rows identical to the committed scores (both policies) | 480 / 480 | 1,130 / 1,130 |
| (A) parser rebuilds committed `truncated_completion` | 480 / 480 | 1,130 / 1,130 |
| (B) scorable (kill 2 needs ≥ 80%) | 480 (100%) | 1,129 (99.9%); 1 CPU-limit kill (Mbpp/125#0, an (A) visible fail) |
| (B) their reward 1.0 | 123 | 165 |
| (B) of those, fail EvalPlus (false-pass share, Wilson 95%) | 15 (12.2%, 7.5–19.1%) | 23 (13.9%, 9.5–20.0%) |
| (B) of those, fail even our visible suite | 0 | 2 (Mbpp/85#9, Mbpp/300#3) |
| (B) partial credit | n/a (binary) | 35 (3.1%) |
| (B) of (A)'s visible-only passes, paid 1.0 (Wilson 95%) | **15 / 15** (79.6–100%) | **21 / 21** (84.5–100%) |
| ↳ hand grade of those (`extended-overreject`, 16 Nov) | 14 wrong, 1 over-rejected | 18 wrong, 2 over-rejected, 1 unclear |
| (B) MBPP tasks mapped to `Muennighoff/mbpp` sanitized by id | n/a | 113 / 113 (106 with their prompt text inside ours) |
| (B) their parser on the bare completion, not scored (R4) | 417 bodies lose the first indent to `last_reply`'s strip, 62 full functions, 1 verbatim | 1,130 / 1,130 "no code parsed" (no python fence) |

The ruler (rule R7): "fails EvalPlus" means it fails base or plus, under `exact` for HumanEval (atol > 0 there, so the
comparator makes no difference) and `evalplus` for MBPP. A completion EvalPlus passes is "not shown wrong", never
"correct". The hand grades bound the false-pass counts. Of the paid visible-only passes, 1 (HumanEval) and 2+1 (MBPP)
are not wrong programs, so the counts of programs read wrong and paid are 14 and 18.

## Prediction against result

| Pre-registered | Result | |
|---|---|---|
| (A) re-derives 123/15 and 163/21 exactly | 123/15; 163/21 (and 163/29 `exact`) | held |
| (B) HumanEval reward 1.0 on 118–128 | 123 | held |
| (B) HumanEval of those, 13–17 fail EvalPlus; share 9–15% | 15; 12.2% | held |
| (B) MBPP ≥ 90 of 113 tasks map | 113 | held |
| (B) MBPP 1.0 set differs from our visible passers by ≤ 5% | 2 of 1,129 (0.2%) | held |
| (B) MBPP partial credit on 8–20% | 3.1% | **refuted** |
| (B) MBPP of their 1.0s, 8–16% fail EvalPlus | 13.9% | held |
| Kill 1 ((A) misses a committed count) | not fired | |
| Kill 2 (< 80% scorable) | not fired (100%, 99.9%) | |

**Why partial credit came in low:** a base model either writes the function or does not. Of 1,129 scored MBPP rows, 929 get
0 and 165 get 1. Partial credit needs 1 or 2 of 3 asserts to pass, and 35 rows land there. The 8–20% range was a guess
about a model that gets close; this one mostly misses outright.

**Decision line (brief header).** It flips to "publish and file" when the port re-derives the committed counts exactly AND
Prime Intellect's HumanEval reward pays ≥ 5% of the visible-passing completions that fail EvalPlus. **Both hold**: the
port matches every row, and the reward pays 15 of 15 (100%). The flip asks the repo owner to decide; this lane publishes
nothing and files nothing.

## What ran (declared, rules R1–R8 of the prediction)

- **Inputs** are the committed samples, with sha256 checked against `scripts/verifiers_env_inputs/mbpp-comparator-2026-11-17/summary.json`.
  Upstream data was pinned and extracted here: `upstream-openai_humaneval.json` (revision `7dce6050`) and
  `upstream-mbpp-sanitized.json` (revision `d81b8291`, 427 rows), each with its source file's sha256.
- **(A)** is `environments/rlvr_codegen/`. The reply is the last assistant message, read unstripped, then
  `rlvr.generate`'s indent repair and `truncate_completion`, then `rlvr.env.evaluate_code_policies` with both
  comparators. `vf-validate` gives 48/48 and 113/113 held-out valid (gold 1.0, untouched reply 0.0), and the
  `vf-debug` prompt matches `prompt_sha256`. The gate log is `docs/probes/verifiers-env/gate.md` in the private lab; it is not in this repo.
- **(B) HumanEval.** prime-envs `20ef7a4a` `HumanEvalTask.passed` is imported and run unmodified through a `vf.Trace`,
  on their own prompt and tests. A runtime adapter runs their `verify.py` inside `rlvr.sandbox`. One shim was needed,
  because the sandbox forbids signalling another process; it is in
  `scripts/verifiers_env_upstream/verify.diff`. Their 3.0 s budget is kept.
- **(B) MBPP.** prime-environments `cf220ee8` `mbpp.py` is the v0 API and does not import under verifiers 0.4.1, so
  `extract_code` and `pass_rate` are ported line by line (`scripts/verifiers_env_upstream/prime_rewards.py`). Each
  completion is one sandbox call.
- **The adapter (R4).** Both rewards read a chat reply. Each gets `"```python\n" + P + "\n```"`, where P is the exact program (A) runs. As is,
  the MBPP reward parses nothing from a base-model completion, and `last_reply` strips the HumanEval body's indent.
  The table reports both, unscored. So (B) measures their tests and execution, not their parsing of an unfenced
  completion.
- **Environment.** One virtualenv with verifiers 0.4.1, evalplus 0.3.1 (`--no-deps`), numpy 2.4.6 and
  human-eval 1.0.3. The lab venv's `pip freeze` was byte-identical before and after. All pins and upstream shas are in
  `docs/probes/verifiers-env/env.txt` in the private lab; that file is not in this repo.
- `summary.json`'s derived sections were recomputed from the committed rows after the hand-grade cross-reference was added
  to `derive()`. Nothing was re-scored; the check recomputes the same function.

## What this cannot say

Nothing about a trained model, or about any model other than Qwen2.5-Coder-1.5B. Nothing about Prime Intellect's other
environments, or about their rewards on chat-model replies, which their parsers were written for. Their reward on our
completions goes through the R4 adapter. The ruler is EvalPlus's extended suite.

## Proposed LESSONS row

This write-up was made in the private lab, which has no LESSONS file. In this repo the row is in `LESSONS.md`. The check verifies it
character for character.

| verifiers-env (our reward audit as a verifiers v1 environment; Prime Intellect's HumanEval/MBPP rewards on the same 1,610 saved completions), 2026-11-26 | (A) the port re-derives the committed counts exactly; (B) Prime Intellect's HumanEval reward 1.0 on 118-128 of 480, 13-17 (9-15%) of those fail EvalPlus; MBPP: >= 90 of 113 tasks map, their 1.0 set within 5% of our visible passers, partial credit on 8-20%, 8-16% of their 1.0s fail EvalPlus. Kills: (A) misses a count; (B) < 80% scorable (`predictions/verifiers-env.md`; origin {"kind": "repo", "url": "https://github.com/PrimeIntellect-ai/verifiers", "label": "operator 25 Nov 2026: a smaller version of Prime Intellect's own tooling; verifiers v1 (MIT, v0.4.1 of 3 Nov 2026) and prime-envs environments/code/humaneval (reward 1.0 iff the official tests pass), read 25 Nov"}) | (A) 480/480 and 1130/1130 rows identical to the committed scores: HumanEval 123 visible / 15 fail extended, MBPP 163 / 21 (EvalPlus comparator). (B) HumanEval 1.0 on 123/480, 15 fail EvalPlus (12.2%); it pays 15/15 of the visible-only passes (14 read wrong by hand). MBPP 113/113 map, 1.0 on 165 (2 beyond our visible passers), 23 fail EvalPlus (13.9%), partial 3.1%; it pays 21/21 of the visible-only passes (18 read wrong by hand) | **held** on 7 of 8 lines; **refuted**: MBPP partial credit 8-20%; neither kill fired | `results/verifiers-env-2026-11-26/README.md` |

## If filed upstream

A draft, to file or not. **It has not been filed.** Target: `PrimeIntellect-ai/prime-envs`.

> **Title:** humaneval: add a HumanEval+ extended-suite metric beside the reward (on saved completions, the reward pays 15 programs HumanEval+ shows wrong)
>
> We ran the reward of `environments/code/humaneval` (commit `20ef7a4a`) on 480 saved Qwen2.5-Coder-1.5B completions for 48
> HumanEval tasks. `HumanEvalTask.passed` ran unmodified through a `vf.Trace`. Two things were not yours as shipped:
> (1) `verify.py` ran inside our own sandbox, which forbids signalling another process, so its `worker.kill()` path was
> shimmed (4 lines out, 7 in; diff linked); (2) the completions come from a base model, not replies to your instruction, so each
> reply was the completed function in a python fence. Your parser and tests then ran as they are.
> - The reward is 1.0 on 123 of 480. Of those 123, 15 (12.2%) fail EvalPlus's HumanEval+ extended inputs, and 14 of
>   those 15, read by hand against the prompt, are wrong programs (for example, unsorted "sorted unique" output).
> - The reward pays all 15. This is expected, since the official tests are the only tests it runs. In RL it means the
>   policy is paid for those programs, and the reward alone cannot show it.
> - Re-derive: `python scripts/check_verifiers_env.py` in [rlvr-lab](https://github.com/Michiel-DK/rlvr-lab), from the committed rows.
>
> **Proposal:** keep the reward as it is, and add the HumanEval+ extended pass as an `@vf.metric`, beside the reward and
> never in it, so a run reports how much of its reward the extended suite contradicts. A metric (not a weight-0 reward)
> cannot be promoted into the reward by a TOML weight. We can send a PR.

(The MBPP environment is in `prime-environments` and runs on the v0 API, and community-environments #786 already covers
its crash, hang and memorisation faults. No second issue is proposed.)
