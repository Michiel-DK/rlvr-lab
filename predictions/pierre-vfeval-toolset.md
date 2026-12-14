---
lane: lab-rlvr-pierre-vfeval-toolset
date: 2026-12-10
origin: null
decision: lab-rlvr-pierre-multiturn-env-live-vfeval (answered A, 30 Nov 2026)
reader_question: can pierre's firm agent be rolled out live in verifiers (tools plus a user simulator) with no model call, and does its reward match the replay's?
---
# pierre-vfeval-toolset

**What it asks:** can pierre's firm agent be rolled out live in verifiers, with tools and a user simulator, and does its
reward then match the replay's? It is the live-rollout half of `environments/pierre_firm_agent`; the later three-model
live run (`predictions/pierre-vfeval-keyed-full.md`) uses it. CPU only, no model call. `origin: null`: the work item
carried no `origin` object, only a decision id.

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


Written 10 Dec 2026, before any toolset code exists and before anything is scored. Before this commit the build read:
- pierre at `ed3b9a9dbdfa`: `showcase/pierre/agent/{tools,registry,backend,_shortlist,_dispatch_dedup,loop,factory,trace}.py`
  and the shape of the fixture recordings. It did not read `_formatters.py` in full.
- verifiers 0.4.1: `mcp/toolset.py`, `mcp/server.py`, `envs/user_sim`, `agent.Interaction`, `task.score/rescore`.
- the merged environment and report of PR #27.

It ran no tool and diffed no result.

## What is built

1. **`PierreToolset(vf.Toolset)`.** pierre's 11 tools are ported, not imported. They answer from `firms.json` at
   `ed3b9a9`, read through `git show` and pinned by sha256, as a deterministic in-memory store.
   - "From the recorded fixtures" is read as **pierre's data fixture plus its store**, not a table of recorded answers.
     A lookup table could not answer a call no model made before, so a live `vf-eval` would break on it. The recorded
     results (8 fixture recordings, 84 stored sessions) are the **test** of the port.
   - The tools are advertised bare (`TOOL_PREFIX = None`), with pierre's descriptions and schemas.
   - The shortlist, saved lists, ids and the per-turn dedup cache live in a `vf.State` subclass.
   - A tool exception becomes pierre's error dict. It is never raised.
2. **`PierreFirmEnv(vf.Env)`, a fixed-turn user simulator.** It sends the case's turns
   (`checks.case_turn_texts(case)`) in order through `Interaction.turn`. There is no user model.
3. **`final_state` for a live run.** `PierreTask.grade` reads it from the toolset's state on `trace.state` when there is
   no `trace.info["pierre_replay"]`. Replay scoring is unchanged: the 31 merged tests and
   `check_pierre_multiturn_env.py --rerun` stay green.

## The test

**The scripted stand-in policy.** For each stored session, the policy is that session's recorded tool calls and answers,
with no model. The toolset runs each call, and its outputs replace the recorded results. The session's `final_state` is
replaced by the toolset's state. The trace is built with `replay.trace_from_records` and scored by `PierreTask.rescore`.

**A session counts as reproducible when** every toolset result equals the recorded result, as JSON values, **and** the
toolset's final state equals the recorded `final_state`.

**The claim.** On every reproducible session, `passed`, `r_traj`, `r_final` and both `failed_checks` lists equal that
session's row in `results/pierre-multiturn-env.json`. That holds **by construction**: an identical trace gives an
identical score. The non-trivial numbers are the reproducibility counts.

## Prediction (unsure)

| measure | prediction |
|---|---|
| sessions reproducible (all results and final state equal) | 78 to 84 of 84 |
| individual tool calls whose result equals the recorded one | ≥ 97% |
| reward match on reproducible sessions | 100%, by construction |
| reward match on non-reproducible sessions (reported, not part of the claim) | not predicted |
| toolset in an in-process MCP server | exactly the 11 bare names, input schemas equal to pierre's registry |

A session that does not reproduce is listed with its cause. Candidate causes, guessed before any run:
- repair rounds (the auditor re-asks, and the calls run again);
- a write repeated within a turn (the dedup cache), or a `list_id` counter;
- `firms.json` changing between the recording and `ed3b9a9`.

## Kills

1. **Fewer than 60 of 84 sessions reproduce.** Then the port, or the data pin, is wrong. The post says so, and the
   toolset is not offered for a keyed run.
2. **A reproducible session whose reward differs from the replay row.** That would mean the live path builds a different
   trace than replay does, which is a bug in the env wiring. The build is not reported as working on that.

## Not tested, by design

- verifiers' harness launch (`prepare_uv_script` resolves packages; the build installs nothing) and the MCP-over-HTTP
  transport. The toolset is registered into an in-process `MCPServer` and its tools are listed. A full `vf-eval` with a
  model is the gated keyed run.
- pierre's claim auditor (a model) and its repair rounds. A live verifiers rollout has neither.
- termination records, which pierre's loop writes. A live verifiers rollout has its own stop conditions, and they are not
  mapped.
