# EXP-0024: The router look-ahead in the RAM copy mode

- **Date:** 2026-12-19
- **Status:** done. The change is in the daily build (AGENTS.md rule 5 passed).
- **Result:** With `--resident-experts` on Windows, the router look-ahead (`RouterLookahead`) never started: the engine
  decided it while the startup's unbuffered handles were open. Now it starts, and it warms the pages of the next
  layer's predicted experts that only the model file holds. The output does not change. With 20.5 GiB of free RAM at
  the start: write +9.4% (4 + 4 runs, 95% range −3.9 to +21.1%), and +7.9% in a series with the look-ahead forced on
  in the old build (3 + 3 runs). With 22.8 GiB free (rule 5): write +2.6% (−6.4 to +7.5%), read +0.1%.
  `STRATA_COLD_OVERLAP=1` is slower: write −29% with 20.5 GiB free.
- **Question:** With about 20 GiB free at the start, the decode reads 48 to 51 MB of experts from the model file in
  each verify window, one layer after the other, before the CPU pool computes the layer (12 to 15 ms,
  [EXP-0023](EXP-0023-prompt-release.md)). Do the engine's look-ahead and its background reads
  (`STRATA_COLD_OVERLAP=1`) hide this time, with the same output?
- **Hypothesis:** The look-ahead applies the next layer's router to the MoE input of the current layer and asks
  Windows for the pages of the predicted experts (`PrefetchVirtualMemory`). Then the next layer finds some of its pages
  in RAM.

## The cause

- `generate.cpp` starts the look-ahead only when `FileExpertSource::warms()` is true. `warms()` is false while the
  file tier has unbuffered handles: the warmed pages would be read a second time.
- With `--resident-experts` on Windows, the engine fills the expert cache and the RAM copy through unbuffered handles
  (`begin_startup_unbuffered`). It closes them after the RAM copy is built (`end_startup_unbuffered`), after the
  decision about the look-ahead.
- So the look-ahead never ran in this mode: the server log had no line "routing-aware prefetch". Upstream decides in
  the same order (v0.2.34).

## The change

- `FileExpertSource::warms()` ignores the startup's unbuffered handles: they close before the first verify window.
- If the engine cannot map the file again after the startup, it detaches the look-ahead: the file tier then stays
  unbuffered, and there are no pages to warm.
- The look-ahead only warms pages. It does not change which experts the engine computes, or how.
  `STRATA_LOOKAHEAD=0` turns it off, as before.

## Setup

- VagaStrata `main` (`49d0abef8`, the engine of `8d1811432`: A) and the change (`463ebb6f3`: B). RTX 5060 Laptop GPU
  8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS
  ([models.md](models.md)).
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K (`--resident-experts`, `--adapt-async 1 --adapt-swaps 96`,
  `STRATA_ROW_PF=4096`, `STRATA_FILE_RELEASE=1`).
- `vaga/bench.py`, one-shot, a 4,096-token prompt and 256 written tokens, greedy. Parts A and B: `--pcie-frac 0` and
  `--stats` (the output repeats). Rule 5: the run config as it is.
- Free RAM at the start: 21.9 to 22.9 GiB. For the start with 20.5 GiB, a small program held 1.7 to 2.1 GiB.
- Part A uses two switches of build A. `STRATA_LOOKAHEAD_STATS=1` starts the look-ahead in any mode, and it warms and
  scores the predictions. `STRATA_COLD_OVERLAP=1` reads a layer's experts from the file on background threads while
  the pool computes the experts that are ready.
- Labels `exp24-*` in [`data/bench.jsonl`](data/bench.jsonl). `exp24-fix-r21-new` started with 21.6 GiB free (the
  small program held too little) and is not in the comparison at 20.5 GiB.

## Results [V]

**1. The output.** All 22 runs with `--pcie-frac 0` gave the same output (`8a02e36f018b`, as in EXP-0023): both
builds, all switches, 20.5 to 22.7 GiB free at the start. The six runs of rule 5 gave `3cffb54ce0f0`.

**2. Part A, about 22 GiB free** (one run each; the RAM copy was 12.26 to 12.65 GiB, so the file reads differ):

| Label | Setting | Write (tok/s) | Verify window (ms) | Host work before the pool (ms) | File reads (MB, ms in each verify window) |
|---|---|---:|---:|---:|---|
| `exp24-id-base` | as it is (no look-ahead) | 55.3 | 39.9 | 6.7 | 17.5, 4.5 |
| `exp24-id-la` | the look-ahead | 57.0 | 38.8 | 4.6 | 11.3, 3.4 |
| `exp24-id-co` | cold overlap | 52.5 | 42.0 | 8.2 | 10.5, 8.5 |
| `exp24-id-laco` | both | 53.8 | 41.1 | 6.1 | 10.7, 5.9 |

**3. Part A, 20.5 GiB free** (build A; the order: base, la, la, base, laco, co, base, la):

| Setting | Write (tok/s) | Verify window (ms) | Host work before the pool (ms) | File reads (MB; ms) | Lowest free RAM (GiB) |
|---|---|---|---|---|---|
| as it is | 40.8, 41.2, 42.0 | 54.2, 53.6, 52.6 | 20.1, 18.4, 19.6 | 46 to 52; 11.4 to 13.9 | 2.0 to 2.2 |
| the look-ahead | 44.5, 44.4, 43.9 | 49.6, 49.7, 50.2 | 16.6, 15.8, 16.2 | 48 to 50; 12.5 to 12.8 | 2.1 to 2.8 |
| cold overlap | 29.1 | 75.7 | 37.2 | 49; 48.4 | 2.4 |
| both | 35.7 | 61.8 | 23.6 | 54; 30.7 | 2.1 |

- The look-ahead: write +7.9% (the medians), and the ranges do not overlap. The read speed did not change.
- Cold overlap reads about 1 GB/s: its threads bring the pages in by page faults, one at a time. The synchronous
  fetch asks for all slices of a layer in one `PrefetchVirtualMemory` call and reads about 3.7 GB/s (without that
  call, the host work doubles: [EXP-0021](EXP-0021-cpu-expert-path-profile.md)).

**4. The predictions** (`STRATA_LOOKAHEAD_STATS=1`, 20.5 GiB free; scored against the routed experts outside the expert
cache, 7.0 in each layer):

| Prediction | Recall | Precision | Experts predicted for each layer |
|---|---:|---:|---:|
| the top 10 of each token (the default) | 0.62 | 0.38 | 11.4 |
| the top 14 of each token | 0.71 | 0.29 | 17.0 |
| the top 20 of each token | 0.78 | 0.21 | 25.6 |
| the 4 experts with the most votes of the verify window's tokens | 0.29 | 0.52 | 4.0 |
| the 8 experts with the most votes | 0.48 | 0.45 | 7.5 |

- 22 to 24% of the decode's reads from the file had been warmed (14 to 15% with about 22 GiB free).
- The predictor thread used 20 to 25 ms of each verify window with 20.5 GiB free (11 to 13 ms with about 22 GiB).
  For 6 to 10% of the layers, the thread was still busy and made no prediction.

**5. Part B: the change at 20.5 GiB free** (`--pcie-frac 0`; the order A, B, B, A, then B, A, A, B):

| | Write (tok/s) | Read (tok/s) | Lowest free RAM (GiB) |
|---|---|---|---|
| A (`8d1811432`) | 43.7, 41.6, 37.1, 37.2 | 616, 622, 771, 589 | 2.1 to 2.7 |
| B (`463ebb6f3`) | 43.4, 42.8, 45.1, 42.1 | 745, 593, 643, 610 | 2.3 to 2.7 |
| Change of the medians (95% range) | +9.4% (−3.9 to +21.1%) | +1.2% (−20.6 to +20.0%) | |

- A became slower during the series: its file reads took 12.2 to 17.5 ms in each verify window, those of B 13.7 to
  15.5 ms. A hotter SSD is a possible cause [E].

**6. Rule 5** (the run config as it is, 22.8 to 22.9 GiB free at the start, the order A, B, B, A, A, B):

| | Write (tok/s) | Read (tok/s) | Lowest free RAM (GiB) |
|---|---|---|---|
| A | 56.5, 54.8, 54.3 | 1,182, 1,106, 1,173 | 2.6 to 3.0 |
| B | 56.2, 56.9, 53.4 | 1,076, 1,215, 1,174 | 2.9 to 3.0 |
| Change of the medians (95% range) | +2.6% (−6.4 to +7.5%) | +0.1% (−12.6 to +12.9%) | |

## Conclusion

- The change keeps the output. With about 20 GiB free at the start, the write speed is about 8 to 9% higher. With
  22.8 GiB free, it is not slower within the noise. It is in the daily build.
- The look-ahead warms only 22 to 24% of the decode's reads from the file in time. Three causes: most warmed experts
  are not used (precision 0.38), and their reads share the SSD with the needed reads; the predictor thread is slow; a
  warmed page still costs a page fault at its first use.
- Cold overlap in its present form is slower on Windows. Do not use `STRATA_COLD_OVERLAP=1`.
- Next (ROADMAP Now item 1): read the predicted experts into the stage buffers on background threads, with fewer and
  surer predictions, an explicit thread priority, and the reads in the order of their layers. The sources are in
  [upstream.md](upstream.md) (the review of 2026-12-19) and [papers.md](papers.md) (the scan of 2026-12-19).

## Switches added

- None. `STRATA_LOOKAHEAD=0` turns the look-ahead off, as before.
