# pierre-vfeval-toolset: results (10 Dec 2026)

**What it asks:** can pierre's firm agent be rolled out live in verifiers, with no model call? It is the live-rollout half
of `environments/pierre_firm_agent`, and the later three-model live run builds on it. Prediction:
`predictions/pierre-vfeval-toolset.md` (committed `72c2de8`, before any toolset code). Numbers:
`results/pierre-vfeval-toolset.json`. Check: `scripts/check_pierre_vfeval_toolset.py [--rerun]`. ⚠️ not re-derived in
this tree: the check and the environment package are in the private lab only. On 14 Dec 2026 the check ran over the
original data file in a copy of the private lab and exited 0 (`Stored 84/84 reproducible, reward equal 84/84 (all
84/84); calls 194/194; fixtures 8/8`). The public `pierre-vfeval-toolset.json` is that file with its spend fields
(`cost`, `prices_as_of`) removed; the check compares those fields too, so it does not pass on the public copy as is.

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

## Question

Can pierre's firm agent be rolled out live in verifiers, with tools and a user simulator and no model call? Does its
reward then match the replay's (PR #27)?

## Result

- Stored sessions reproducible by the scripted policy: **84/84** (tool results equal 84/84, final state equal 84/84, termination records 0).
- Reward equal to the replay's (verdicts and both failed_checks lists): **84/84** reproducible sessions; 84/84 of all stored sessions.
- Tool calls: 194/194 results equal the recorded result; port equals pierre's own code at the pin on 194/194; pierre's own code equals the record on 194/194.
- Fixture recordings: 8/8 reproducible, reward equal 8/8; calls equal 30/30.
- Advertised over MCP: 11 bare tool names; descriptions and input schemas equal pierre's registry: True.

**Prediction vs result.** Every prediction held, at the top of its range: 84 sessions reproduced against a predicted
78–84, and 100% of calls against a predicted ≥ 97%. Neither kill fired. None of the three guessed causes of
non-reproduction occurred:
- no recorded call repeats a write within a turn;
- there is no repair round whose calls differ;
- `firms.json` has not drifted since the recordings.

**What the reward equality shows, and what it does not.** On a reproducible session the live trace equals the
replay trace, so equal reward is **by construction**. The 84/84 shows that the live wiring builds the same trace and
reads the same state:
- the user simulator's turns;
- the MCP call path;
- the toolset's state as `final_state`;
- the task's live branch.

It is not a second test of the grader. The informative numbers are the reproduction counts.

## How it was run

`scripts/pierre_vfeval_toolset.py` reads pierre's 84 stored sessions and 8 fixture recordings at `ed3b9a9` with
`git show`. Nothing is copied here; `manifest.json` lists path and sha256. For each session, the scripted stand-in
policy (no model) plays the recorded tool calls and answers:
- the turns are sent by `env.run_fixed_turns`, the env's own control flow;
- each call goes through `MCPServer.call_tool` on the toolset registered in-process (argument validation, verifiers'
  `_with_state` wrapper, the JSON text a model would read);
- the toolset answers from `firms.json`; it never sees a recorded result;
- `PierreTask.rescore` scores the live trace.

Each call is also run through pierre's own dispatcher and store at the pin, imported from a `git archive` in a temp
dir. This separates a port bug from data drift. There were none of either.

## Not exercised (declared)

- verifiers' harness program and the HTTP transport and state channel between a rollout and its tool server. The test
  replaces `_pull_state` / `_push_state` with one in-memory `PierreState`. Launching a harness runs
  `prepare_uv_script`, which resolves packages, and this build installs nothing.
- How a harness writes MCP results into the trace. The scripted policy writes `json.dumps(result)`. A harness writes
  MCP's text, and the task parses it back as JSON.
- Concurrent tool calls. The in-process seam never interleaves calls. verifiers' chat harness (`null`) runs one
  response's calls sequentially (`harnesses/utils/core.py:409`). A harness that ran them concurrently would lose a write
  (`_with_state` is last-write-wins), and this toolset has no write barrier.
- pierre's claim auditor and its repair rounds. They are a model, and a verifiers rollout has neither.
- Termination records. A verifiers stop is not mapped onto pierre's loop causes; there are 0 in the stored data.
- MCP validates arguments in lax mode (`"2024"` → `2024`; unknown keys are dropped). pierre passes arguments as given.
  pierre's schemas are `strict` on the Anthropic API, so a live Claude run should not send either.

## LESSONS row

The prediction → result row is in `LESSONS.md`.
