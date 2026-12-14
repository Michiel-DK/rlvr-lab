# qwen3.5-9b.jsonl: run conditions the meta rows do not carry

**What this is:** the run conditions of `qwen3.5-9b.jsonl` that its meta rows cannot hold. The runner writes the meta
rows, they are never edited by hand, and the runner was not changed for this run, so these conditions are recorded here.

- **Ollama:** `ollama version is 0.40.22`, as the meta rows record. Nothing was pulled or upgraded during the run.
  Model digest, in every meta row: `qwen3.5:9b-q4_K_M` `56671c2ab938…`, for both the builder and the critic.
- **Self-review.** The critic is `qwen3.5:9b-q4_K_M` for every builder, so in this file the critic and the builder are
  the same model.
- **Prompt cache off for every row.** Every row in this file was made with `LLAMA_ARG_CACHE_RAM=0` in the Ollama
  server's environment. That turns off llama-server's prompt cache, whose default of 8192 MiB grew the 4B's model
  process about 110 MB per call (see `qwen3.5-4b.NOTES.md`). The setting was checked before each of the run's two
  invocations (`ps eww` on `ollama serve`, count 1 both times).
- **Seeds do not reproduce on this Ollama.** With the same seed, a second run does not give the same answer. A separate
  replay on 12 Dec showed this. It also shows in a 5-task smoke run made with the same seeds about 3 minutes before the
  full run (a scratch file, not committed): 7 of the 9 builder calls the two runs share gave a different answer. The
  rows are what was sampled once, and no row was re-run.
- **Order of the run.**
  - Two invocations: `--stage builder` (12 Dec 02:29–03:32 WET), then `ollama stop qwen3.5:9b-q4_K_M`, then
    `--stage critic` (03:32–03:57).
  - Because the builder is also the critic here, the unload did not avoid a model swap; it only emptied the server.
- **Swap.** The reading at the start was 444.44 MB, and the run's limit was that reading + 2 GB. A watchdog read swap
  every 20 s through both stages; the highest reading was 444.44 MB, so swap did not grow.
