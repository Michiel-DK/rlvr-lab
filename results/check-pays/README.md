# check-pays: the run rows

**What this is:** the rows of the check-pays experiment. It asks how much a check around a code model adds over
the bare model: running the visible tests and retrying, or a model critic and a retry. It also asks whether that gain
shrinks as the model gets stronger. The question and its scoring rules are in `predictions/check-pays.md`. The verdict
is in `READOUT.md`.

**Public copy (14 Dec 2026).** These files were copied from the private working lab. The rows are unchanged except
for two edits: the per-call spend fields (`usd`, `max_usd`, `prices_read_date`) are removed, and the `--max-usd` spend
cap is cut from the recorded command lines. Every other field is the same, row for row.

## Files

Each run file holds the rows for one builder model, one JSON object per line: meta rows (the command and the run
settings), then one row per model call.
- `qwen3.5-4b.jsonl`: qwen3.5 4B (`q4_K_M`, served locally by Ollama), 430 rows.
- `qwen3.5-9b.jsonl`: qwen3.5 9B (`q4_K_M`, local), 415 rows. Here the builder is also the critic, so the critic arm
  measures self-review.
- `claude-haiku-5-5.jsonl`: Claude Haiku 5.5 (hosted API), 370 rows. Its critic is the local 9B.
- `qwen3.5-4b.NOTES.md` and `qwen3.5-9b.NOTES.md`: run conditions the meta rows cannot carry.
- `summary.json`: the readout numbers per model, as the check script printed them (spend fields removed).

## Re-derive

```sh
python3 scripts/check_check_pays.py results/check-pays/*.jsonl
```

Rerun it with a Python that has numpy (`rlvr/metrics.py` imports it); the script also imports the seeded task order
from `scripts/check_pays_order.py`. It exits 0 and prints `check_check_pays: OK. 3 file(s) re-derived from their rows`,
with every pass rate, difference, interval and silent-error count in `READOUT.md` unchanged. Only the dollars-per-solved
column reads 0.0, because the spend fields are gone. `tests/test_check_scripts.py` runs it on these files. `python3 -m
lab check` does not read this directory; the runner that produced the rows (`scripts/run_check_pays.py`) is in the
private lab only.

## Declared before any run

- **HumanEval/83.** Its own reference solution times out on the extended suite under the lab's time budget
  (`docs/08-results-verifier-adequacy.md`). The case set is fixed at 162, so it stays in. Every arm fails it on the
  extended tests unless an answer runs faster than the reference. It is the same constant in every arm, worth at most
  1 silent error per arm.
- **Grading is serial.** Two runs grading at once on one machine compete for CPU, and the sandbox's time limit can
  then kill a correct answer. No two runs were graded at the same time.
- **Each run can be stopped and resumed.** A restart skips every call already in its file. The files were appended
  to, never regenerated.
