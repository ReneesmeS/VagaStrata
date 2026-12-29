# Research

This folder records what we measure and what we learn. Each experiment has one file.
Raw results go to [`data/`](data/). Papers and upstream work that we watch go to [papers.md](papers.md) and
[upstream.md](upstream.md).

Tags: **[V]** we measured or read it, **[C]** a claim by others that we did not reproduce, **[E]** our estimate.

## Experiments

| ID | Date | Question | Result | Status |
|---|---|---|---|---|
| [EXP-0001](EXP-0001-engine-comparison.md) | 2026-12-04 | Which engine runs Qwen4-35B-A3B fastest on the test laptop? | Strata: fastest write speed and long-prompt read speed | Done |
| [EXP-0002](EXP-0002-memory-modes.md) | 2026-12-04 | Which memory mode fits 8 GB of VRAM and 32 GB of RAM? | Only the RAM copy mode (`--resident-experts`) works well (2026-12-09: the arena with a pin cap works too, EXP-0021) | Done |
| [EXP-0003](EXP-0003-qsa-16-head-bug.md) | 2026-12-04 | Why do quantized-KV prompts fail on a 16-head shape? | Two prompt kernels had 24 heads written in | Done, fixed upstream |
| [EXP-0004](EXP-0004-server-long-prompt.md) | 2026-12-04 | Does the API server read a 117K-token prompt correctly and fast? | Yes: 931 tok/s, correct answer, follow-up from the cache | Done |
| [EXP-0005](EXP-0005-sync-0.2.27.md) | 2026-12-04 | Is the sync to upstream v0.2.27 slower or less correct? | Not slower; write speed without the draft layer +26 to +40% (medians) | Done |
| [EXP-0006](EXP-0006-where-the-time-goes.md) | 2026-12-04 | What limits the write speed on this laptop? | The CPU expert pool: 36% of each token (48% with drafts), at a quarter of the RAM bandwidth (the cause: RAM latency, EXP-0021); "no GPU/CPU overlap" was wrong (corrected 2026-12-09) | Done |
| [EXP-0007](EXP-0007-server-check-new-build.md) | 2026-12-04 | Does the server work on the synced and trimmed build? | Yes: 7 of 7 checks; long prompt 1,092 tok/s; next turn 1.3 s | Done |
| [EXP-0010](EXP-0010-quality-gate.md) | 2026-12-04 | Does VagaStrata answer as llama.cpp does, apart from near-ties? | The answers change with the adaptive tier and the draft policy (not prompt reuse); without them they repeat. Paths that should agree differ by a mean KL of about 0.05 (see EXP-0012) | Done |
| [EXP-0019](EXP-0019-kv-in-ram.md) | 2026-12-08 | Does a KV cache in page-locked RAM (`--kv-resident`) give the expert cache enough VRAM at 256K to make the engine faster? | Yes: 67 to about 1,610 expert slots, hit rate 7 to 14% to 60 to 75%; with `STRATA_FILE_RELEASE=1` write +13.8%, read +32.7% (4K) and +68% (24K); KV streaming does not change the output; 2.9 GiB less free RAM during a request, and a larger RAM headroom does not help | Done |
| [EXP-0034](EXP-0034-engine-round-0.2.44.md) | 2026-12-28 | Does the engine of the review of v0.2.44 pass, and are `--vram-physical` and longer copy windows worth it? | The same bits, not slower. `--vram-physical`: write +5.4%, read +4.5%. Copy windows of 12: about +5% on file edits. The new picture reader reads pictures with transparency | Done (in the daily build); both options are in the run config (D-030) |
| [EXP-0033](EXP-0033-replies-read-again.md) | 2026-12-27 | How often does the engine read its own reply again in a follow-up request, and why? | In 41 of 380 follow-ups: 85,922 tokens, 87 s together, up to 11 s for one. The server now avoids eight causes, and it reads each real tool call right (44 of 44; before, 34) | Checked with the model |
| [EXP-0032](EXP-0032-ram-copy-gives-back.md) | 2026-12-22 | Can the engine give parts of the RAM copy back to other programs while it runs, so that Windows does not write to the page file? | Yes: below 3.5 GiB of free RAM it frees pieces of 1 GiB in 0.09 s each, also between requests, and takes them again later. Another program took 6 GiB: nothing went to the page file | Done |
| [EXP-0031](EXP-0031-upstream-0.2.37.md) | 2026-12-22 | Is upstream's engine 0.2.37 faster than ours on this laptop, and which part of a window? | No: the same speed within the noise. Its CPU pool was 19% faster for the same experts; five parts are ported with the same output bits (pool −9%, window −3%) | Done |
| [EXP-0030](EXP-0030-dflash2.md) | 2026-12-22 | Does upstream's DFlash2 drafter write faster here than the draft layer of the model file? | A little: +6 to +9% on the same words, with a stricter threshold and 200 MiB less VRAM than upstream's version. All changes of these days with it: write +24%, read 2.6 times (20.5 GiB of free RAM at the start) | Done |
| [EXP-0029](EXP-0029-dense-blocks.md) | 2026-12-22 | How much VRAM do the dense matrices lose to the driver's allocation size? | 550 MiB; blocks of 32 MiB lose 34 MiB. 1,933 instead of 1,608 expert slots at 256K; write 62.8 to 71.4 tok/s with 20.5 GiB of free RAM at the start (2 + 2 sessions) | Done |
| [EXP-0028](EXP-0028-ram-copy-follows-the-use.md) | 2026-12-22 | Can the engine choose the experts of the RAM copy while it runs, so that few windows need the model file? | Yes: with 20.5 GiB of free RAM at the start, a verify window of the warm server reads about 16 instead of 68 experts from the file; one-shot runs read 47% faster; no switch. The lowest free RAM is 3.1 instead of 1.5 to 2.0 GiB | Done |
| [EXP-0027](EXP-0027-same-bits-ports.md) | 2026-12-21 | Do the zero-copy path of upstream #8076, the AVX2 scales of #8693 and the row prefetch as the engine's default make the engine faster, with the same output bits? | Yes: the zero copy on Windows removes the host's copies before each pool call; write +7.8% with a fixed 11 GiB RAM copy. The three changes together, about 20 GiB free: +11% in one-shot runs (five pairs, 95% range +1.3 to +21.5%), +2.9% on the warm server (within the noise). The same output in all fixed runs | Done (in the daily build) |
| [EXP-0026](EXP-0026-draft-layer-precision.md) | 2026-12-21 | Do more precise experts in the draft layer (IQ4_NL instead of Q2_0) and the cost-aware draft window make the engine write faster, with the same output? | No. IQ4_NL experts probably accept more drafts (0.674 against 0.627 over five texts, not proved), but take 133 expert slots: write −1.2%. The cost-aware window keeps the windows short: no gain. With 20.5 GiB free: +1.6% (95% range −6.6 to +9.8%). The build without the switches of EXP-0023 and EXP-0025 is not slower (rule 5) | Done (no change of the run config) |
| [EXP-0025](EXP-0025-read-ahead.md) | 2026-12-19 | Can the decode read the predicted experts before their layer needs them, with the same output? | Yes: the look-ahead waited for its own page requests (18 of 25 ms in each verify window); now I/O threads read the predictions into the stage buffers (the default on Windows with a RAM copy). The same output. With 20.5 GiB free: write +9.0% (95% range +5.8 to +12.2%), half the synchronous file reads; with 23 GiB: +2.8% (within the noise) | Done (in the daily build) |
| [EXP-0024](EXP-0024-lookahead-start.md) | 2026-12-19 | Do the router look-ahead and the background reads hide the decode's reads from the model file with about 20 GiB free at the start, with the same output? | The look-ahead never started with `--resident-experts` on Windows (the startup order); now it does. The same output in all runs. With 20.5 GiB free: write +9.4% (95% range −3.9 to +21.1%); with 22.8 GiB: +2.6% (within the noise). It warms only 22 to 24% of the file reads in time. `STRATA_COLD_OVERLAP=1`: write −29% | Done (in the daily build) |
| [EXP-0023](EXP-0023-prompt-release.md) | 2026-12-18 | Can a prompt read the experts outside the RAM copy without the growth of the working set, with the same output and speed? | Yes: the pages that a prompt copies from the mapped file go back while less than 3 GiB of RAM is available. The same output in all runs. With 20.5 GiB free at the start, the lowest free RAM was 2.1 GiB (before: below 1.5 GiB, the run stopped). With 22.7 GiB free: write −0.4%, read −4.2% (both within the noise), 1 GiB more RAM free | Done (in the daily build) |
| [EXP-0022](EXP-0022-lossless-options.md) | 2026-12-13 | Which options of our engine make the run config faster without a loss of quality, with about 20 to 24 GiB of free RAM at the start? | `--adapt-async 1`: write +7.0% on the warm server (95% range −0.2 to +14.1%), the same read speed. A draft head subset: drafting 1.9 to 2.7 ms faster for each window, +1.8% on the warm server (noise). `--spec-min-p 0.5` and `--spec 4` slower. With 20.5 GiB free at the start, free RAM falls below 1.5 GiB during a 4K prompt: an engine limit. 2026-12-15: `--adapt-async 1 --adapt-swaps 96` +7.5% | Done: in the run config (D-022) |
| [EXP-0021](EXP-0021-cpu-expert-path-profile.md) | 2026-12-09 | Where does a verify window go on the setup of EXP-0019, and which settings make the CPU expert path faster? | The CPU rows wait for RAM latency: `STRATA_ROW_PF=4096` reads 40 to 47 instead of 27 to 32 GB/s, same output bits. With no PCIe share as well: 34.7 to 34.9 instead of 36.0 to 36.9 ms for each window. E-cores make the pool slower. The host works alone 2.6 to 3.3 ms before each pool call (6.6 ms when the experts outside the RAM copy are read directly from the SSD). The expert arena with 12 GiB pinned by need: warm server write +18.1%, read +30.2% | Done (code changes next) |
| [EXP-0020](EXP-0020-draft-layer-1207.md) | 2026-12-08 | Does Qwen's draft layer of 2026-12-07 make the server write faster? | Shard 1 and the draft layer runtime are updated. With `--spec 3`, write +8.2% against the old layer with `--spec 2` (95% range −2.2 to +18.7%); about 2.1 instead of 1.7 tokens for each verify window | Done |
| [EXP-0018](EXP-0018-pictures-run-config.md) | 2026-12-06 | Pictures in the run config: correct, and what does the loaded reader cost? | Correct answers; 4.6 to 6.6 s with the reader start, 1.4 s from the cache; a reader fault does not stop the engine. The loaded idle reader: write −8.8%, read about −3% (its 1 GiB of RAM, no CPU) | Done |
| [EXP-0017](EXP-0017-shared-gpu-memory.md) | 2026-12-06 | Why does the server not start with much free RAM, and how large can the RAM copy be? | All GPUs share one pool of 18,311 MiB; the desktop's 1.4 GiB was not counted. The fix reads the pool: the server starts, the copy is 15.04 GiB, and it writes 19% faster than with a 14 GiB budget | Done |
| [EXP-0016](EXP-0016-warm-benchmark-resolution.md) | 2026-12-06 | How small a change can the warm-server benchmark show? | Read speed ±2.4% (A/A, 3 + 3 sessions; one-shot runs: 5 to 22 points wide); write speed −8.4 to +7.3%, no better than one-shot runs (the write speed falls about 7% in a session). The server does not start when the full RAM copy is made (larger than the GPU's shared WDDM segment) | Done |
| [EXP-0015](EXP-0015-ports-0.2.28.md) | 2026-12-05 | Do the useful commits of upstream v0.2.28 help here? | Decode output bit-identical; the new prompt path agrees better with the decode path; write +7.9%, read +1.5% (within noise); server check 7 of 7 and pictures work | Done |
| [EXP-0014](EXP-0014-pictures.md) | 2026-12-05 | Can the server read pictures, and at what cost? | Yes: correct answers; CPU reader about 2 s and 1 GiB of RAM for each picture; GPU reader 0.14 s but 1.1 GiB of VRAM | Done; [docs/RUN.md](../docs/RUN.md) has the settings (EXP-0018) |
| [EXP-0013](EXP-0013-upstream-switches.md) | 2026-12-05 | Do three upstream switches make the run config faster without a change of the output? | `DF_PLE`, `GRAPH_PRIO`, `LFUSE_PAIR`: bit-exact, write +2.5%, read +5.2% (within noise), server check 7 of 7; the overlap switch: no clear result | Done |
| [EXP-0012](EXP-0012-precision-of-the-paths.md) | 2026-12-05 | Where does the engine lose precision? | Speed defaults bit-exact; no 4-bit prompt path for our model; KV formats: no significant perplexity change; experts on the GPU: −2.5% perplexity (significant); the large differences come with chat markup | Done |
| [EXP-0011](EXP-0011-commit-double-charge.md) | 2026-12-04 | Why do some starts stop with `pinned-memory-exhausted`? | A refused page-locked allocation keeps its commit charge; the engine now registers the RAM copy after the allocation: 9 of 9 starts ok (old: 6 of 51 failed), same output, same write speed, read −2.6% | Done |
| [EXP-0009](EXP-0009-expert-profile.md) | 2026-12-04 | Does a traced expert profile beat the uniform one? | No: write +2% (noise), read -11%; keep uniform | Done |
| [EXP-0008](EXP-0008-engines-balanced.md) | 2026-12-04 | VagaStrata against llama.cpp, one tool, balanced order | Write +31% (42.2 against 32.3 tok/s), read 4.2 times (707 against 170) | Done |

## How to add an experiment

1. Copy the template below to `EXP-<next number>-<short-name>.md`.
2. Write the question before you measure.
3. Run the measurement with [`vaga/bench.py`](../vaga/bench.py) when you can. It appends to `data/bench.jsonl`.
   For a change of a few percent, use [`vaga/bench_warm.py`](../vaga/bench_warm.py) (`data/bench_warm.jsonl`).
   A result line names local files with placeholders: `<run config 256K>` (with the context size) and `<pack>`.
4. Write the result and the conclusion. Give each number with its hardware, settings and date.
5. Add a row to the table above. Add an entry to the [changelog](../CHANGELOG.md) if the result changes the code.
6. Name each new switch (environment variable or option) that the experiment adds.
   A switch stays a maximum of about two weeks (decision [D-009](../docs/DECISIONS.md)).

## Template

```markdown
# EXP-NNNN: <title>

- **Date:**
- **Status:** planned | running | done | stopped
- **Question:**
- **Hypothesis:**

## Setup

- Commit, build options, shape:
- Model files and their SHA-256:
- Hardware and OS:
- Settings (engine options, environment):
- Free RAM at start:

## Method

## Results

| Case | Write (tok/s) | Read (tok/s) | Notes |
|---|---|---|---|

## Conclusion

## Next step

## Switches added
```
