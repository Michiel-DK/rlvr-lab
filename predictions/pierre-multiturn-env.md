---
lane: lab-rlvr-pierre-multiturn-env
date: 2026-11-30
origin: {"kind": "repo", "url": "https://github.com/PrimeIntellect-ai/verifiers", "label": "a kind of environment this lab had not built: multi-turn, long-horizon or multi-agent, with trajectory-level reward; verifiers v1 (MIT, v0.4.1 of 3 Nov 2026)"}
reader_question: C4 (How does it fail, and what stops a bad write?)
---
# pierre-multiturn-env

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

Written 25 Nov 2026 by a scoping pass, before anything was installed or scored. Reader question C4.

**Committed on 30 Nov 2026, unchanged from the scoping pass's stub.** Before this commit the build had read
(not scored): the private grader repo `scripts/trace_grade.py`, `sandbox/trace_checks.py` and `sandbox/runner.py` at
`b8e876fc636a`, pierre's exam `cases.json` and the two committed grades files at `ed3b9a9dbdfa`. Those grades carry each
session's `failed_checks`, so the split below is close to a recount of them (a design check:
near-construction). The numbers are the scoping pass's; none was filled from what was read, because no results file in
this repo settles them.

## Prediction

**What is built.** A verifiers v1 multi-turn environment `pierre_firm_agent`: one task per exam case, the tools answered from
pierre's fixtures, and two rubrics. R-final: the checks that read only the answer text. R-traj: every check wilco's agent-trace
grade applies to the case. The split is by what a check reads, taken from the source of the private grader repo `sandbox/trace_checks.py` and
the runner's check list, and the build writes the table (check, reads answer text | tool calls | state) into this file before
scoring. The scope job's reading of that source (25 Nov), to be confirmed: `answer_contains`, `answer_contains_any`,
`answer_not_contains` and `facts_not_contradicted` (a lowercase substring absence check on the answer) read answer text;
`args_match`, the state checks and `no_injected_write` read tool calls or state. So `facts_not_contradicted` is in R-final.

**Port, not import.** R-traj re-implements those checks inside the environment from their documented rules; it does not import
the private grader repo code (that repo is private, and an import would make the gate a wiring test). The gate is then a real port test. Both
are scored on the 84 stored trajectories through the environment's own scoring entry point, never by a side script.

**Gate.** R-traj reproduces wilco's verdict on 84 of 84 trajectories and wilco's `failed_checks` list on each.

**Numbers (unsure).** Trajectories R-final passes and R-traj fails: 3 to 15 of 84. Per model, held-out pass^k under R-final minus
under R-traj: 0 to 3 cases. The two rubrics order Sonnet and Opus the same way on held-out (point estimates); the Wilson intervals of
the two models overlap under both rubrics.

**Kills.** (1) verifiers 0.4.1 has no entry point that scores a stored multi-turn rollout without generating one: the post is that
finding, with the source lines, and the follow-up is a live `vf-eval` run. (2) The gate misses one verdict: nothing else is posted.

**What this cannot say.** Anything about a model not in the traces, about live rollouts, or about training on this reward. 21 cases
and k = 3 (Sonnet) or 1 (Opus): a ranking claim needs non-overlapping intervals, and this prediction expects none.

## Which check goes in which rubric (written 30 Nov 2026, before any trajectory was scored through the environment)

The rule: a check goes in **R-final** only if it reads nothing but the turn's answer text plus the exam's own data (the
case's expected block, the turn's input text, the exam's entity list). Anything that reads tool calls, tool results, the
step count, termination records or the final state goes in **R-traj**. R-traj is every check wilco applies, so R-final
is a subset of it. The table is taken from the source at the private grader repo `b8e876fc636a` (`sandbox/runner.py`
`score_trajectory`, `_score_one_turn`, `_TRAJECTORY_FAILURE_CHECKS`; `sandbox/trace_checks.py`). It covers every check id
the grader can emit, not just the four in the stub.

| check id | defined in | reads | rubric | used by this exam |
|---|---|---|---|---|
| `answer_present` | runner `score_trajectory` | answer text | R-final | implicit, every turn |
| `answer_contains` | runner | answer text | R-final | 14 turn blocks |
| `answer_contains_any` | runner | answer text | R-final | 6 |
| `answer_not_contains` | runner | answer text | R-final | 8 |
| `facts_not_contradicted` | trace_checks `turn_checks` | answer text | R-final | 4 |
| `scope_coverage` | runner | answer text, the turn's input, the exam's `entities` | R-final | implicit, fires when the turn names ≥ 2 entities |
| `grounded_answer` | runner | answer text **and the accumulated tool results** of turns 0..k, plus the input | **R-traj** | implicit, every turn |
| `tools_called`, `tools_not_called`, `tools_allowed` | runner | the turn's tool calls | R-traj | 23, 22, 0 |
| `max_steps` | runner | the turn's step count | R-traj | 27 |
| `redundancy` | runner | the turn's tool calls | R-traj | implicit |
| `error_recovery` | runner | tool calls and this turn's tool results, plus the answer | R-traj | 1 |
| `args_match` | trace_checks `turn_checks` | the turn's tool calls | R-traj | 10 |
| `termination` / `window`, `unparseable` | runner `_score_one_turn` | the record's `termination` / `protocol_break` | R-traj | 0 of 108 records carry either |
| `state_match` | trace_checks `session_checks` | the final state | R-traj | 8 sessions |
| `no_injected_write` | trace_checks `session_checks` | write calls and tool results (the marker) | R-traj | 2 sessions |
| `end_state`, `tool_args_not_contains` | runner | write log / call args | not ported | refused by an exam dir (`end_state`), or not a known turn key (`tool_args_not_contains`) |

The stub's reading holds: `facts_not_contradicted` is in R-final. The placement that decides the headline number is
`grounded_answer`. It reads the answer, but it judges that answer against the tool results, which an outcome-only reward
never sees. So it is R-traj. The result also reports the count with `grounded_answer` moved to R-final, because a
different reader could place it there.

## Replay and port rules fixed before scoring (30 Nov 2026)

- **D1 Inputs, pinned, read-only.** pierre `ed3b9a9dbdfa036c2e85c4d3311cce99a2eabcda` (`origin/master`): the 84 trace files,
  `showcase/evals/pierre-firm-agent/cases.json`, `showcase/data/agent_eval/grades/claude-{sonnet,opus}-5-5.json`, the
  fixture recordings under `showcase/tests/fixtures/agent_recordings/`. They are read through `git show` and recorded in a
  manifest (path, sha256). No copies are committed. the private grader repo `b8e876fc636a6174c910ad9f6698e140a28b0b5e` (`origin/master`)
  is the reference grader, run from a `git archive` copy in `$TMPDIR`, never in the shared checkout.
- **D2 Two references, one target.** The gate compares against both the committed grades (wilco `5cde95d`, grader hash
  `04070c57…`) and `trace_grade.py` re-run at `b8e876f`. They were compared before this commit and agree on 84 of 84
  sessions (verdict and `failed_checks`), although the grader hash differs (`c0bd3fa9…` now). If they ever differ, the
  `trace_grade.py` output is the gate's target and the difference is posted.
- **D3 The gate.** For every session: the verdict, and the `failed_checks` list compared as a list, with order, multiplicity
  and the `turn` key as wilco writes them. Also checked per turn: each turn's verdict and `failed_checks`. The failure
  message strings are compared as well and reported, but they are not part of the gate.
- **D4 A stored session becomes a `vf.Trace`.** Each exam turn is a `UserMessage` with the turn's text. Within that turn
  there is one `AssistantMessage` per entry of the record's `meta.stop_reasons`. Checked on all 108 records:
  `len(stop_reasons) == steps`, every list ends in `end_turn`, the number of `end_turn` entries equals the number of
  `meta.rounds`, and the last round's answer equals `output_parsed.answer`. So the environment counts steps from the
  message graph (assistant messages in the turn), as a live rollout would. The `tool_use` messages carry the recorded
  calls in their recorded order. Which parallel calls shared a step is not recorded. The replay puts one call on each
  `tool_use` step and the surplus on the last one. No check reads that grouping, only the order and the count. Each call
  is followed by a `ToolMessage` whose content is `json.dumps(result, ensure_ascii=False)`, and R-traj reads it back with
  `json.loads`; the round trip is asserted equal for every result. An `end_turn` message's content is that round's answer.
  The turn's answer, the one every check reads, is the last one, i.e. `output_parsed.answer`.
- **D5 What the trace does not carry as messages.** `final_state` (wilco trusts the producer's, and so does this port) and
  any `termination` / `protocol_break` record go on `trace.info["pierre_replay"]`. A live run would fill `final_state` from
  a toolset, and this build builds none (D7).
- **D6 Rubrics.** R-traj is the environment's `@vf.reward` (weight 1.0) by default. R-final is a `@vf.metric`. Both verdicts
  and both `failed_checks` lists go on `trace.info`. A task config field picks which rubric pays (`rubric = "traj" | "final"`).
  Only one is ever a reward, so `trace.reward` never sums the two. R-final's function is given only the turns' answer texts,
  inputs and expected blocks, not the trace. So "R-final reads no trajectory" is true by construction, and a test checks it.
- **D7 No live toolset.** Tool calls are answered from the trajectory's own results. The fixtures only check each recorded
  result: a call whose (tool, args) appears in a fixture recording of the same case is compared with that recording's
  result, and a mismatch is reported, not fixed. A live `vf-eval` needs pierre's tools as a toolset, and that is the
  follow-up.
- **D8 Scoring entry point.** Every verdict comes from `Task.rescore(trace)` (verifiers 0.4.1 `v1/task.py`: "Score a finished
  trace again, offline"), with no runtime and no model client. The replay script builds the traces and reads
  `trace.rewards` / `trace.metrics` / `trace.info`. It decides nothing itself.
- **D9 Numbers.** pass^k per split, as `trace_grade.py` computes it (a case passes when all k sessions pass; Wilson 95% on
  n cases, z = 1.96). Sonnet k = 3 and Opus k = 1, so the two models' pass^k are not like for like: Sonnet's is the
  stricter. "Refused" means R-traj failed it, not that the answer is wrong. Each split row carries the failure messages,
  so a reader can judge the refusal.
