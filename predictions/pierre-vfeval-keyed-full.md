---
lane: lab-rlvr-pierre-vfeval-keyed-full
date: 2026-12-11
origin: null
decision: lab-rlvr-pierre-vfeval-toolset-keyed-run (11 Dec 2026; models Haiku 5.5, Sonnet 5.5, Opus 5.5; no Fable)
reader_question: does the live rollout of pierre's firm agent run end to end with real models, and how do Haiku 5.5, Sonnet 5.5 and Opus 5.5 score on it?
---
# pierre-vfeval-keyed-full

**What it asks:** does the live rollout of pierre's firm agent hold at scale (63 episodes per model, all 21 cases,
k=3), and how do Claude Haiku 5.5, Sonnet 5.5 and Opus 5.5 score on it? `origin: null`: the work item carried a decision
id, not an `origin` object.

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

The spend cap, the prices and the spend prediction of the original are removed from this copy. The spend-guard section
is summarised without its dollar thresholds, its projection rule and its worst-case-episode estimate, and "cap" reads
"spend stop" or "spend ceiling" in three places. The run design, the prediction table (less its cost row) and the
kills are otherwise unchanged.

Written 11 Dec 2026, before any model call and before the dry-run of this build. The smoke (PR #30, merged) ran Haiku on
4 train cases at k=1: 4/4 r_traj.

## The run (fixed now)

- Command: the verified `vf-run` command in `environments/pierre_firm_agent/README.md` ("Live `vf-run` with a real
  model"), unchanged except: no `--select.include.ids` (all 21 cases), `-m` per model, `-c` (concurrency) up to 3, and
  `-r 1` per run.
- **k=3 as three replicate runs per model** (`rep1`, `rep2`, `rep3`, each 21 cases at `-r 1`), so spend is tallied
  between chunks and a spend stop leaves whole replicates missing, not scattered cells.
- Order: Haiku rep1–3 → Sonnet rep1–3 → Opus rep1–3. If the spend stop fires, the missing cells are Opus.
- Seat pinned to the MCP chat harness (`null`), subprocess runtime, Anthropic's OpenAI-compatible endpoint. `--dry-run`
  first, confirming harness `"id": "null"`.
- **No system prompt** (`system_prompt: null` in the smoke's resolved config). pierre's stored sessions ran with
  pierre's prompt, its auditor and repair rounds; this run has none of them. Not changed now: it would break
  comparability with the smoke.
- Pins: pierre `ed3b9a9`, exam sha256 `5ec783ed…`, `firms.json` `d162fe0e…`; prices from pierre `prices.json` at
  `8a0afc9`.

## Spend guard and fallback (pre-registered; dollar thresholds removed from this copy)

- A running spend tally after every replicate, from each call's recorded usage.
- **Before each replicate chunk:** start it only if the tally plus 1.5 × the projected chunk stays under a fixed
  ceiling. **During a chunk:** a watcher re-prices the completed episodes every 10 s and stops the run's process if the
  ceiling is passed. Episodes in flight are not visible until they finish, so the guard is a margin, not a proof; Opus
  runs at `-c 2` to keep the blind spot to two episodes.
- **Fallback if the ceiling binds:** Opus runs rep1 (k=1 on all 21 cases) first, then rep2 and rep3 only while the chunk
  rule holds. Missing replicates are named.
- Infra failures (`ok=false`, API errors, rate limits) are reported as missing cells, not as model failures.

## Prediction

Comparison scale (the replay rubric on pierre's stored sessions, `results/pierre-multiturn-env.json`): per-episode
R-traj pass **Sonnet 51/63 (81%), Opus 17/21 (81%)**; R-final Sonnet 63/63, Opus 20/21. pass^k R-traj: Sonnet
train 8/11, heldout 7/10; Opus train 9/11, heldout 8/10.

| measure | prediction |
|---|---|
| live path runs end to end for all three models | yes; ≥ 60/63 episodes `ok` per model |
| Haiku r_traj per episode | 38/63 (60%), range 25–50 |
| Sonnet r_traj per episode | 44/63 (70%), range 32–55 |
| Opus r_traj per episode | 46/63 (73%), range 34–57 |
| r_final per episode | above r_traj for every model: Haiku ~48, Sonnet ~55, Opus ~56 of 63 |
| pass^3 r_traj (cases all 3 reps pass), per model | Haiku 9/21, Sonnet 12/21, Opus 13/21 |
| ordering Opus ≥ Sonnet ≥ Haiku (per-episode r_traj) | **holds** (weak: Opus vs Sonnet is close to a coin toss; Haiku last is the confident half) |
| check that fails most, all three models | `grounded_answer` (the money-in-millions and derived-value flaw in the README); second `error_recovery` or `answer_contains` for Haiku, `tools_called`/`args_match` for Sonnet and Opus |
| "in line with the replay scale" | **lower**: each model's per-episode r_traj below 81%, but its Wilson 95% interval overlapping the stored one for Sonnet and Opus. Direction from the missing system prompt, auditor and repair rounds |

"In line" is decided as: the live per-episode Wilson 95% interval overlaps the stored one (Sonnet 51/63, Opus 17/21;
Haiku against the pooled 68/84). Overlap = in line; no overlap = not in line, with the direction named.

## Kills

1. **An environment cause fails a check** (a trace the grader cannot parse, state crossing between concurrent rollouts,
   a tool error from the toolset not the exam's planted one). The scores of that model are not taken as model scores
   until it is fixed with a test.
2. **`check --rescore` does not reproduce every live verdict** on the committed traces.
3. **The spend ceiling would be crossed.** The run stops by the guard above; the report names the missing cells.

## Not tested, by design

- Fable. A system prompt (pierre's or any other). Concurrent tool execution inside one response.
- Comparability with pierre's showcase numbers: no auditor, no repair rounds, other prompts. This is a new run, not a
  re-run.
