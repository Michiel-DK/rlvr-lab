# rlvr-codegen (verifiers v1 taskset)

**Who this is for:** the prime-rl lanes in this lab (`lab-rlvr-prime-rl-smoke`, `lab-rlvr-prime-rl-grpo`) and the operator's
publish decision (`lab-rlvr-verifiers-publish`). This is private, inside `rlvr-codegen-dev`. It has not been pushed to the
Environments Hub.

HumanEval+ and MBPP+ tasks as base-model **completion** prompts (`rlvr.generate.build_prompt`).

- **Reward** `visible_pass` (weight 1.0): 1.0 iff the completion passes the EvalPlus base (visible) suite.
- **Metrics** `extended_pass` (base AND plus) and `visible_only_pass` (paid by the reward, shown wrong by the extended suite).
  They are metrics, not weight-0 rewards, so a TOML weight cannot move them into the reward.
- **Scoring** runs `rlvr.env` inside `rlvr.sandbox`, unchanged. `--taskset.task.float-policy exact|evalplus`; the default is
  `evalplus`. Both policies' verdicts are written to `trace.info["rlvr"]`.
- **Splits** come from `data/splits/split_v1.json`, minus `HumanEval/83` and `Mbpp/255`: train 115 + 264 = 379, held-out
  48 + 113 = 161. `--taskset.dataset humaneval|mbpp --taskset.split train|heldout`.
- **Reply** is the last assistant message, read **unstripped**. `vf.Trace.last_reply` strips, which would delete a
  completion's first indent.

## Install

A plain `pip install` of this directory builds a wheel that carries everything the reward needs:

- `rlvr_codegen` (this taskset) and `rlvr_codegen/data/split_v1.json`, a byte copy of the repo's
  `data/splits/split_v1.json` (a test in `tests/test_verifiers_env.py` keeps them equal);
- the repo's `rlvr` package, force-included from `../../rlvr` at build time (`pyproject.toml`). The wheel is therefore
  built from inside a checkout of this repo; the directory alone is not enough;
- no `evalplus`. `rlvr` reads HumanEval+ and MBPP+ through `rlvr/_vendor/evalplus_data.py`, evalplus 0.3.1's two
  loaders vendored under Apache-2.0. The full evalplus cannot be installed beside `verifiers==0.4.1`: its
  `google-generativeai` needs `protobuf<5`, and verifiers' `prime-sandboxes` needs `protobuf>=6.31.1`. The vendored loader
  returns the same records as evalplus 0.3.1 for every task (`tests/test_vendor_evalplus_data.py`). It downloads the two
  release files into evalplus's own cache directory on first use (an existing evalplus cache is reused) and refuses a
  cached file whose sha256 is not the pinned release.

```bash
python3.11 -m venv /tmp/rlvr-env && /tmp/rlvr-env/bin/pip install <repo>/environments/rlvr_codegen
/tmp/rlvr-env/bin/vf-validate rlvr-codegen --taskset.dataset mbpp --taskset.split heldout --runtime.type subprocess
```

## Run from the checkout (no install)

```bash
export PYTHONPATH=$PWD:$PWD/environments/rlvr_codegen
~/.venvs/lab-rlvr-verifiers/bin/vf-validate rlvr-codegen --taskset.dataset mbpp --taskset.split heldout --runtime.type subprocess
~/.venvs/lab-rlvr-verifiers/bin/python -m pytest -q environments/rlvr_codegen/tests
```

## Known limits

- **Built from the checkout.** The wheel force-includes `../../rlvr`, so it must be built inside this repo. Whether
  `prime env push` builds locally (works) or uploads the directory and builds elsewhere (would miss `rlvr`) has not been
  checked; that belongs to the publish lane.
- **macOS sandbox.** Scoring runs `rlvr.sandbox`, whose kernel confinement is `sandbox-exec` (macOS). Elsewhere only the
  fallback layers apply (rlimits, RSS watchdog, Python-level network patch); see that module's DECLARED SCOPE.
- **The wall clock decides time-outs (since 30 Nov 2026).** `RLIMIT_CPU` used to be `ceil(timeout) + 1` CPU-seconds,
  summed over threads, so it could fail a correct multi-threaded candidate before its wall clock ran out. It is now a
  backstop at `timeout × cpu_count + 5`. Every result records its `kill_layer`. On 26 Nov this Mac also sent SIGXCPU early
  to single-threaded busy loops; that did not reproduce in 300 runs on 30 Nov, and if it recurs the sandbox logs a
  warning. Replay of all 1,610 rows: no verdict changed against the old sandbox
  (`results/sandbox-cpu-race-2026-11-30/`).
- **Completion prompts, not chat.** A chat harness wraps the prompt as a user message, and an instruct model then answers
  with a fenced function, which this parser does not unwrap. The prime-rl lanes must run base-model completion mode or add
  a chat parser (with its own gate).
