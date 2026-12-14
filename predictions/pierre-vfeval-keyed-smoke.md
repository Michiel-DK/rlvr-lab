---
lane: lab-rlvr-pierre-vfeval-keyed-smoke
date: 2026-12-11
origin: null
decision: lab-rlvr-pierre-vfeval-toolset-keyed-run (11 Dec 2026; third model Claude Haiku 5.5)
reader_question: does the live rollout of pierre's firm agent run end to end with a real model?
---
# pierre-vfeval-keyed-smoke

**What it asks:** does the live rollout of pierre's firm agent run end to end with a real model? It is the smoke run
before the full three-model pass (Haiku 5.5, Sonnet 5.5 and Opus 5.5, 21 cases, k=3). It finds out whether the live path
from PR #29 (toolset plus fixed-turn user simulator) runs with a real model, and it records the command the full pass
will use. `origin: null`: the work item carried a decision id, not an `origin` object.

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

The spend prediction and spend cap of the original are removed from this copy.

Written 11 Dec 2026, before any model call and before any dry-run. Before this commit the build had read:
- verifiers 0.4.1 `vf-run --help` for this taskset, `cli/run.py`, `cli/resolve.py`, `configs/client.py`,
  `configs/agent.py`, `clients/eval.py` and `harnesses/null/harness.py`;
- the environment README and the PR #29 report.

Two facts from that reading:
- The null harness speaks only `chat_completions`. Its config field is a `Literal`.
- The CLI is `vf-run`, not `vf-eval`.

## The run

- Model: `claude-haiku-5-5`, k=1, one episode at a time.
- Seat pinned to the MCP chat harness (`null`).
- Endpoint: Anthropic's OpenAI-compatible `https://api.anthropic.com/v1`, with the key read from an env var.
- Exam, `firms.json` and prices come from pierre at pinned shas.
- **Cases (fixed now):**
  - `shortlist-swap-three-turns`: 3 turns, writes, final state. This is the replay's smoke case, and it runs alone first.
  - `hq-and-ticket-quillmoor`: 1 turn, read only.
  - `tool-failure-timeout`: 1 turn, a planted tool error.
  - `saved-list-from-results`: 2 turns, the second turn writes from the first turn's result.
- Reward is `passed` under the default rubric `traj` (wilco's agent-trace checks, ported). `r_final` is recorded beside it.

## Prediction (unsure)

| measure | prediction |
|---|---|
| live path runs end to end on ≥ 1 case (tool calls served over MCP, user-simulator turns 2..n sent, trace scored) | yes, after at most one fix to command or config |
| most likely first failure | the endpoint and dialect fit (Anthropic's OpenAI-compatible endpoint behind verifiers' chat relay: auth, tool schema or usage shape). Second: the `null` harness id read as None, so the seat falls back to `bash`. Third: how the chat program writes MCP results into `ToolMessage` content, which makes the grader fail checks for an environment reason. Flag spelling is not likely: `--help` settled it. |
| cases that pass `r_traj` (of the 4) | 2 of 4 (range 1 to 3). Stored Sonnet and Opus sessions pass 15/16 on these cases, but those runs had pierre's system prompt and auditor. This run has neither, and Haiku is the smallest model. |

## Kills

1. **The path does not run end to end on any case, and the cause is outside the environment package's own code.** The
   report names the blocking cause. The full pass is not queued until it is fixed.
2. **A failed check traced to the environment, not to the model** (for example, `ToolMessage` content the grader cannot
   parse). The scores are not taken as model scores until that is fixed in the package, with a test beside it.

## Not tested, by design

- Sonnet 5.5 and Opus 5.5 (the full pass), and k > 1.
- Comparability with pierre's showcase numbers. A live rollout has no auditor, no repair rounds and not pierre's
  prompt, so it is a new run.
