# rlvr-lab — CLAUDE.md

One area (does a test-pass RL reward teach correct code?), one case set (`docs/CASES.md`),
predictions written down first. Read `SHOWCASE.md` and `LESSONS.md` before changing any method.

## Lab bearings

```sh
python3 -m pytest -q                      # the gate
python3 -m lab check                      # re-derives the published audit from results/; exit 1 on drift
python3 -m lab check results/<run>.json   # a lane's single-file results
python3 -m lab diff <a> <b>
python3 -m lab run <method> --name <run>  # needs a committed predictions/<run>.md; never overwrites
# internal dev harness (private): checked out locally at harness/, gitignored, not part of this tree
```

## Lab rules

- `results/` is committed evidence. A lane reads it and never regenerates it.
- A number is posted only with the command that re-derives it. A number `lab check` cannot
  re-derive carries "⚠️ not re-derived" on the page, or the check fails.
- Work in a worktree from `origin/main`; open a PR; never merge from a lane.
- What cannot be public does not go in this repo. Results from the private working lab enter only as public copies:
  private paths, internal workflow words and spend figures removed, each marked "Public copy" with its date.

---

## History

The audit shipped 2026-08-14/15 (Phases A–C and E of `docs/07-rescope-verifier-adequacy.md`; A–C are written up in
`docs/08-results-verifier-adequacy.md`): mutation-score gaps +3.6pp / +6.4pp, a pre-RL base-model gap rate of
12.2% / 12.9% (MBPP corrected 18 Nov 2026), and a 39-task own-repo transfer set. Artifacts are in `results/` and
`data/e-corpus/`.

Not done: Phase D (training, $30–80) and Phase G (mid-training arm, gated on D and on reading PRISM, still unread).
Training is on hold; see the Status section of `README.md`.

`docs/04` and `docs/06` remain canon context; `06`'s three framing corrections bind every public sentence.
