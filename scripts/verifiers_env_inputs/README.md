# Inputs for `scripts/check_verifiers_env.py`

Two result directories the check reads are not in this repo. They come from two lanes that ran in the private lab:
`mbpp-comparator-2026-11-17`, a re-score of the Phase C samples under EvalPlus's float comparator, and
`extended-overreject-2026-11-16`, which holds the hand grades. This directory holds byte copies of only the files the
check reads, so the check runs here without any change to `rlvr/` or `lab/`:

- `mbpp-comparator-2026-11-17/`: `summary.json`, `samples-{humaneval,mbpp}.jsonl` and `scores-{humaneval,mbpp}-{exact,evalplus}.jsonl`
- `extended-overreject-2026-11-16/grades.json`

One change was made, for the leak gate. In `samples-humaneval.jsonl`, the `raw_completion` of HumanEval/93 #8 is model
output, and it held two email addresses and a password-like string. Both are replaced; see `REDACTIONS.json`. The check
accepts that file only if it is byte-identical to the recorded redacted copy, and then it names the substitution in its output.

Run: `python3 scripts/check_verifiers_env.py` (stdlib only).
