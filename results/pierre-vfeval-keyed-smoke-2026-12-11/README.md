# pierre-vfeval-keyed-smoke — 11 Dec 2026

**What it asks:** does the live rollout of pierre's firm agent run end to end with a real model? The smoke run before the
three-model pass in `results/pierre-vfeval-keyed-full-2026-12-11/`. Prediction: `predictions/pierre-vfeval-keyed-smoke.md`,
committed first as `6f8fb4b`.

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

Spend figures (per-case cost, totals, prices) are removed from this copy and from its data files.

## Result

**The live path runs end to end with a real model.** Claude Haiku 5.5 ran 4 cases at k=1 through:
- verifiers 0.4.1 `vf-run`;
- the MCP chat harness (`null`);
- Anthropic's OpenAI-compatible endpoint;
- the toolset served over MCP;
- the fixed-turn user simulator.

The tools were called, turns 2..n were sent, and the trace was scored live.

| case | turns sent | model calls | tool calls | ToolMessage parsed as JSON | r_traj | r_final |
|---|---|---|---|---|---|---|
| hq-and-ticket-quillmoor | 1 | 2 | 1 | 1/1 | 1.0 | 1.0 |
| saved-list-from-results | 2 | 4 | 2 | 2/2 | 1.0 | 1.0 |
| shortlist-swap-three-turns | 3 | 6 | 5 | 5/5 | 1.0 | 1.0 |
| tool-failure-timeout | 1 | 6 | 10 | 10/10 | 1.0 | 1.0 |

That table is run 2, `results/pierre-vfeval-keyed-smoke.json`, made after the second package fix below. Each of its traces
re-scores offline to the same verdict (4/4).

Run 1 came before that fix, `results/pierre-vfeval-keyed-smoke-run1.json`. It also scored 4/4 live, with 16 tool calls. Its traces cannot be re-scored offline, because the final state is not in them.

**Prediction vs result:**
- Live path runs end to end: **held**.
- "After at most one fix": **refuted**. It took 2 package fixes and 2 command/wrapper fixes.
- Cases passing `r_traj`: 2 of 4 predicted (range 1 to 3); **4 of 4 in both runs. Refuted, above the range.**
- Most likely first failure: predicted the endpoint/dialect fit. **Refuted**: the endpoint worked as configured. The
  failures were a relative `PYTHONPATH`, a missing `__main__` in the toolset, and a key loader. Then came a fourth
  failure that nobody predicted: `traces.jsonl` drops `trace.state`.
- **Kill 1 did not fire. Kill 2 fired, on the offline rescore of run 1, and was cleared as it prescribes.** `state_match`
  was graded against `{}` on both write cases, an environment cause (failure 4 below). It was fixed in the package with a
  test, and run 2 is the post-fix result. No check failed live in either run.
- On the planted-error case the tool error came back as pierre's error dict. Haiku retried with the slug, then said that
  the statistics call failed and rebuilt the figures from the by-year listing.

4/4 on four cases at k=1 says the path works. It says little about Haiku's score on the exam: the sample is too small, and
all four are train-split cases, which the stored Sonnet and Opus sessions pass 15/16.

## Failures met, in order (the 401 reached the API but was refused; the only model calls are the two scored runs and two 15-token curl tests)

1. **The tool server could not import the package.** `PYTHONPATH=environments/pierre_firm_agent` was relative, and
   verifiers starts the toolset server from the runtime's own workdir. Its log said
   `No module named 'pierre_firm_agent'`, and the run waited out the 600 s startup timeout.
   - Fix: an absolute `PYTHONPATH` (command only).
2. **The toolset had no `__main__`.** verifiers launches a toolset server as `python -m <toolset module>`
   (`mcp/launch.py:383`), and `toolset.py` did nothing when run that way. The run hung the same way.
   - Fix in the package: `if __name__ == "__main__": PierreToolset.run()` (commit `b3e848a`).
   - Test: `test_module_serves_when_launched_the_way_verifiers_launches_it`. It fails without the guard and passes
     with it.
3. **Upstream 401.** The wrapper sourced the key with `. <(grep …)`, which macOS `/bin/bash` 3.2 does not support, so
   verifiers sent `EMPTY`.
   - Fix: read the key with `sed` into the variable (command only).
   - The same key passed a free `GET /v1/models` (200) and a 5-token `chat/completions` call with Bearer auth (200).
4. **A stored live trace could not be re-scored.** verifiers' `traces.jsonl` does not serialise `trace.state`. A live
   trace re-read from disk therefore graded `state_match` against `{}`, and the write cases dropped to r_traj 0
   offline, although they passed live.
   - Fix in the package: the live grade copies the final state to `trace.info["pierre_live"]`, and a re-read trace
     without that record is refused, never graded against an empty state (commit `30d8e83`).
   - Test: `test_live_trace_rescored_from_json_keeps_final_state`. It fails without the fix.

## Re-derive

```bash
python3 scripts/pierre_vfeval_keyed.py check --path results/pierre-vfeval-keyed-smoke.json --rescore      # run 2
python3 scripts/pierre_vfeval_keyed.py check --path results/pierre-vfeval-keyed-smoke-run1.json           # run 1 (no rescore: pre-fix)
```

`check` re-derives every number in the results file from the committed traces. `--rescore` re-grades each trace through
`PierreTask.rescore`, with no model. ⚠️ not re-derived in this tree: the script and the environment package are in the
private lab only. On 14 Dec 2026 both commands ran over the original files in a copy of the private lab and printed
`check: OK` (run 2: 4 episodes, 4 ok, r_traj 4, r_final 4, 18 tool calls, rescore equal 4/4; run 1: 4, 4, 4, 4, 16 tool
calls). The check also prices each call and compares the spend fields, so it does not pass on this public copy, whose
spend fields are removed. Every other field is unchanged.

## LESSONS row

The prediction → result row is in `LESSONS.md`.
