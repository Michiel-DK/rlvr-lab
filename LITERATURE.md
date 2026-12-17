# Literature

Only what this lab ran against. Each row gives the paper or repo, the claim tested, the run that
tested it, and what held. The lab's reading notes on prior art live in `docs/06-prior-art-and-positioning.md`.

| source | claim tested | run | held? |
|---|---|---|---|
| EvalPlus ([evalplus/evalplus](https://github.com/evalplus/evalplus), `evalplus` 0.3.1) | The original HumanEval/MBPP tests let wrong code pass; the plus-inputs catch some of it | Phase B (mutants of reference solutions), Phase C (Qwen2.5-Coder-1.5B samples) | **yes, here**: extended catches +3.6pp / +6.4pp more mutants, and 12.2% / 12.9% of visible-passing samples fail it (MBPP corrected 18 Nov 2026 for EvalPlus's float comparator; was 17.8% under exact match) |
| Chen et al. 2021, unbiased pass@k (arXiv 2107.03374, eq. 1) | used as the estimator, not tested | Phase C | n/a |
| Prime Intellect's public HumanEval and MBPP rewards, run through [verifiers](https://github.com/PrimeIntellect-ai/verifiers) v1 | not a claim: their rewards as shipped, replayed on the 1,610 saved Phase C completions | verifiers-env, 2026-11-26 | **pays what the visible suite pays**: HumanEval 1.0 on 123 of 480, of which 15 fail EvalPlus (12.2%); MBPP 1.0 on 165, of which 23 fail EvalPlus (13.9%) (`results/verifiers-env-2026-11-26/README.md`) |
| FreeHand (arXiv [2612.02442](https://arxiv.org/abs/2612.02442)), as read in `predictions/check-pays.md` | harness presets help lower-tier hosted models and hurt frontier ones; where the gain stops is left open | check-pays, 2026-12-12 (a narrower setup: one check around a code model, 162 held-out tasks) | **direction only, described and not tested**: tests + retry added +5.56, +4.32 and +2.47 points as the bare model got stronger; on both local models a blind resample added as much (`results/check-pays/READOUT.md`) |
