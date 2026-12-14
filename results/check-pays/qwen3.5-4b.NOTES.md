# qwen3.5-4b.jsonl: run conditions the meta rows do not carry

**What this is:** the run conditions of `qwen3.5-4b.jsonl` that its meta rows cannot hold. The runner writes the meta
rows and they are never edited by hand, so these conditions are recorded here.

- **Ollama:** `ollama version is 0.40.22` (nothing was pulled or upgraded during the run). Model digests are
  in the meta rows: builder `qwen3.5:4b-q4_K_M` `d8b0f5e9760c…`, critic `qwen3.5:9b-q4_K_M` `56671c2ab938…`.
- **Prompt cache.** The file's first 62 `first` rows (lines 2–63, first invocation, 11 Dec 2026 ~22:06–22:13) were made
  while the Ollama server ran with its default prompt cache (`--cache-ram` 8192 MiB). That run stopped at the swap line.
  Every later row (from the second meta row on, 12 Dec 2026 from 01:04) was made with
  `LLAMA_ARG_CACHE_RAM=0` in the server's environment, so the cache was off. This covers the remaining 100 `first` rows
  and all `resample`, `retry_tests`, `critic` and `retry_critic` rows, including those for the first 62 tasks.
  - The cause of the swap growth: the model process grew about 110 MB per call with the cache on, and stayed at
    3.79 GB over 40 calls with it off. This was measured in a separate replay.
  - In this run, the builder process stayed at 3.96–4.04 GB over the remaining calls.
- **Seeds do not reproduce on this Ollama.** With the same seed, a second run does not give the same answer. In a
  separate replay, HumanEval/67 gave 192, 117 and 69 output tokens in three runs with one seed. The rows are what was
  sampled once; re-running a row would not reproduce it, so no row was re-run.
