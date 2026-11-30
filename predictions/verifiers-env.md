---
lane: lab-rlvr-verifiers-env
date: 2026-11-26
origin: {"kind": "repo", "url": "https://github.com/PrimeIntellect-ai/verifiers", "label": "operator 25 Nov 2026: a smaller version of Prime Intellect's own tooling; verifiers v1 (MIT, v0.4.1 of 3 Nov 2026) and prime-envs environments/code/humaneval (reward 1.0 iff the official tests pass), read 25 Nov"}
reader_question: C1 (Can I rerun your evals myself?)
cost: $0, CPU, no model call
---
# verifiers-env

Written 25 Nov 2026 by the scope job `labs-tech-scope-2026-11-25`, before any completion was scored through `verifiers` or through
Prime Intellect's rewards. Reader question C1. No model call.

## Prediction
**What runs.** (A) `environments/rlvr_codegen/`, a `verifiers` v1 package: one `Taskset` per dataset and split, the split chosen
by an argument (`train` for the prime-rl lanes that follow, `heldout` for this replay; `data/splits/` read as committed), a `@vf.reward(weight=1.0)` that is our visible-suite pass (0 or 1) through `rlvr.env` and `rlvr.sandbox`, and the
extended-suite pass logged as a metric with weight 0 (it never enters the reward). (B) Prime Intellect's HumanEval reward
(`prime-envs`) and MBPP reward (`prime-environments`) imported as code and run on the same completions, every execution inside
`rlvr.sandbox` (their reliability guard "is not a security sandbox", their own README). All 1,610 committed completions go through
(A) and (B); nothing is sampled.
**Numbers.**
- (A) re-derives the committed counts **exactly**: HumanEval 123 visible passers, 15 of them failing extended; MBPP 163 and 21
  under the EvalPlus float comparator. Unsure only on the parser: (A) feeds `truncated_completion`, as `rlvr/env.py` did.
  *Settled from a committed file (filled 26 Nov by the lane, before scoring):* `scripts/run_mbpp_comparator_rescore.py`, the
  script that wrote the committed `results/mbpp-comparator-2026-11-17/` scores, executes `s["code_prefix"] + s["truncated_completion"]`
  (its `main`, the `pool.submit(score_sample, ...)` line), and `rlvr/env.py` prepends `task.prompt`. (A) executes exactly that string.
  What stays open is whether (A)'s own parser, `rlvr.generate.repair_first_line_indent` then `truncate_completion` applied to the
  trace's reply (`raw_completion`), rebuilds `truncated_completion` byte for byte on all 1,610 rows: that is gate rule R3 below.
- (B) HumanEval: Prime Intellect's reward is 1.0 on 118 to 128 of the 480 completions (the official tests are our visible suite,
  but their completion parser and indent handling may differ); of those, 13 to 17 fail EvalPlus, i.e. a false-pass share between
  9% and 15% of their passers.
- (B) MBPP: at least 90 of our 113 MBPP+ held-out tasks map by task id to `Muennighoff/mbpp` `sanitized`. On the mapped tasks,
  their reward is 1.0 on a set that differs from our visible passers by at most 5% of samples; partial credit (0 < reward < 1) on
  8% to 20% of completions; of their 1.0s, 8% to 16% fail EvalPlus.
**Kills.** (1) (A) misses any committed count by one or more: the port is broken; post the mismatching rows, no false-pass number,
and the publish item stops on this result. (2) Fewer than 80% of a dataset's completions can be scored by (B) (parser error,
mapping, timeout): no false-pass number for that reward; post the failure counts by cause.
**What this cannot say.** Nothing about a trained model or about any model other than Qwen2.5-Coder-1.5B, whose completions these
are; nothing about Prime Intellect's other environments; the EvalPlus extended suite is the ruler, so a completion it passes is
"not shown wrong", never "correct".

## Mechanism
The official HumanEval tests and MBPP's three asserts are the same visible suites our audit measured, so any reward that pays on
them pays for the same one-in-eight wrong completions the audit found. A port that keeps the reward and the held-out metric apart
must reproduce the audit's counts byte for byte, since the sandbox and the comparator are the same code. Prime Intellect's rewards
differ only in parsing and in MBPP's partial credit, which is why (B) carries ranges where (A) carries none.

## Literature it leans on
- EvalPlus 2305.01210 [F] (`docs/literature-2026-11-16.md` §1 row 1, §2): the ruler, base vs extended suite.
- `docs/literature-2026-11-16.md` §7 "verifiers-env prior art (25 Nov)", read 26 Nov at the commits it names. Where it differs from
  the brief, the lane uses what was read: (i) prime-environments `mbpp.py` is the v0 API (`vf.Parser`, `vf.Rubric`,
  `vf.SingleTurnEnv`, absent from verifiers 0.4.1), so it cannot be imported under v1 and `pass_rate` is a closure: it is
  **ported line by line** (rule R6), not imported. (ii) prime-envs `verify.py` cannot run unchanged inside `rlvr.sandbox`
  (rule R5). (iii) `vf.Trace.last_reply` strips the reply (`verifiers/v1/trace.py`, `last_reply`), which destroys a completion-style
  first-line indent; (A) reads the last assistant message unstripped (rule R2).

## Implementation rules fixed before the run (26 Nov, before any completion was scored)
Where the port differs from the stub's wording or from upstream, it is declared here, not discovered afterwards.

- **R1 Inputs.** `results/mbpp-comparator-2026-11-17/samples-{humaneval,mbpp}.jsonl`, sha256 checked against that directory's
  `summary.json` `samples_sha256` before use; never regenerated. Upstream data pinned and committed as extracted fields with the
  source file's sha256: `openai/openai_humaneval` revision `7dce6050a7d6d172f3cc5c32aa97f52fa1a2e544`
  (`openai_humaneval/test-00000-of-00001.parquet`), `Muennighoff/mbpp` revision `d81b8291e5998f5726ab7f35a0a557e761532aac`
  (`data/sanitized-mbpp.json`, 427 rows, the file the dataset's loader reads for `sanitized`/`test`).
- **R2 (A) the environment.** Tasksets for `humaneval` and `mbpp`, `split` = `train` | `heldout` from `data/splits/split_v1.json`,
  minus `scripts/run_phase_c_sample.py`'s `DEFAULT_EXCLUDE_TASKS` (`HumanEval/83`, `Mbpp/255`, env-limited, declared in docs/08):
  train 115 + 264 = 379, held-out 48 + 113 = 161. The prompt is `rlvr.generate.build_prompt(task).prompt` (its sha256 must equal
  each sample row's `prompt_sha256`). The reply is the last assistant message's content, unstripped. The reward
  `visible_pass` (weight 1.0) and the extended pass share one `rlvr.env.evaluate_code_policies` execution per suite, as the
  committed rescore did (both policies `exact` and `evalplus`, `memory_mb` 512, `default_timeout_s(n)`, plus run when base
  passes under either policy). The extended pass is a **`@vf.metric`**, not a weight-0 reward: verifiers lets a config raise a
  plugged reward's weight (`tasksets.md` "Plugging hooks via config", `exact_match = { weight = 1.0 }`); a metric cannot become
  a reward that way, which is the stronger form of "never enters the reward". The task config's `float_policy` defaults to
  `evalplus` (the comparator docs/08 now publishes); both policies' verdicts are recorded on `trace.info`.
- **R3 (A) parser and gate.** (A) applies `repair_first_line_indent` (only where `PromptSpec.allow_indent_repair`, with
  `expected_body_indent`) and `truncate_completion` to the reply. The replay feeds `raw_completion` as the reply and records
  whether the parsed string equals the committed `truncated_completion`. Kill (1) is judged on the committed counts in
  `summary.json` (HumanEval 123/15 under both policies; MBPP 163/29 `exact`, 163/21 `evalplus`); every row's category under both
  policies is also compared with the committed `scores-*-{exact,evalplus}.jsonl`, and any row drift is posted.
- **R4 (B) feeding a chat reward a base-model completion.** Both of Prime Intellect's rewards read a chat reply. Fed as is, the
  MBPP reward parses nothing from all 1,130 rows (its `extract_code` needs a ```` ```python ```` block containing `def `), and
  the HumanEval reward sees `last_reply` stripped of the body's first indent. Decided by construction: the as-is parse status is
  reported per row (`parse_as_is`), not scored. The scored reply is the **adapter**
  `"```python\n" + P + "\n```"`, where `P = task.prompt + code_prefix + truncated_completion` is byte for byte the program (A)
  executes. So (B) measures their tests and execution, not their parser's luck with an unfenced base-model completion.
- **R5 (B) HumanEval.** Their `HumanEvalTask.passed` runs as imported code from the prime-envs clone, unmodified, through a real
  `vf.Trace`, with `HumanEvalData` built from the pinned `openai/openai_humaneval` row (their `code_prompt`, `test`,
  `entry_point`; their prompt, not HumanEval+'s). The runtime is ours: `write` puts the payload in a fresh sandbox workdir, and
  `run_uv_script` runs their `verify.py` inside `rlvr.sandbox.run_untrusted` with `human-eval==1.0.3` preinstalled in the
  verifiers venv (no network at scoring). One declared shim in a committed copy of `verify.py`, diff committed: the sandbox
  forbids signalling another process (`(allow signal (target self))`), so `worker.kill()` is replaced by closing the parent's
  pipe end (the worker's `recv` then raises `EOFError` and exits) and a bounded `join`. The verdict line is printed with
  `flush=True`, and the parent exits with `os._exit(0)` when a worker is still alive (an infinite loop). Their `TIMEOUT = 3.0` is
  kept; the sandbox wall clock is 20 s. A sandbox wall-clock kill with no verdict line is recorded as `unscored: timeout`.
  "Their reward is 1.0" is `passed == 1.0`.
- **R6 (B) MBPP.** Mapping: our `Mbpp/N` maps to sanitized `task_id == N`. How it matched is recorded, and so is whether the
  sanitized `prompt` text is contained in our MBPP+ prompt. The map is built in the run step, after this commit. `pass_rate` is
  ported line by line from prime-environments `cf220ee8` `environments/mbpp/mbpp.py` (`extract_code`: the first
  `` ```python\s*\n(.*?)``` `` match containing `def `, stripped; then for each `test_list` assert
  `exec(f"{test_setup}\n{code}\n{test}", {})`, counted when no `Exception` is raised; `test_setup` = `"\n".join(test_imports)`).
  It runs as one `rlvr.sandbox` call per completion (`memory_mb` 512, wall clock 20 s). Upstream has no timeout, and a
  `SystemExit` escapes upstream's `except Exception` (community-environments #786, not re-reported). In the sandbox, either
  one leaves the row `unscored` with its cause. Partial credit is `0 < pass_rate < 1`. "Their reward is 1.0" is `pass_rate == 1.0`.
- **R7 The ruler and the denominators.** "Fails EvalPlus" = (A)'s category is not `visible_pass_extended_pass` (it fails base
  OR plus), under `evalplus` for MBPP and under `exact` for HumanEval (the two are identical on HumanEval, `atol > 0`
  tasks). The stub's false-pass share = (their reward 1.0 AND fails EvalPlus) / (their reward 1.0), over scored rows. The
  operator's flip uses a different denominator, and both are derived: of the rows where (A) passes visible and fails extended
  (HumanEval 15; MBPP 21 under `evalplus`), the count and share their reward pays 1.0. The flip line is HumanEval ≥ 5% of 15,
  i.e. one row. The MBPP "differs from our visible passers" number = |{their 1.0} △ {(A) visible pass}| / mapped samples.
  The MBPP shares use mapped, scored rows.
- **R8 What runs where.** (A) and (B) run in `~/.venvs/lab-rlvr-verifiers` (verifiers 0.4.1, evalplus 0.3.1 installed
  `--no-deps` because its LLM-provider dependencies conflict with verifiers', numpy 2.4.6 as in the lab venv), with
  `PYTHONPATH` = this worktree, 4 workers. No model is loaded or called, `vf-run` is not run, and no endpoint is contacted.
