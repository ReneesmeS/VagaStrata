# EXP-0025: The decode's read-ahead into the stage buffers on Windows

- **Date:** 2026-12-19
- **Status:** done. The change is in the daily build (AGENTS.md rule 5 passed).
- **Result:** The router look-ahead of [EXP-0024](EXP-0024-lookahead-start.md) waited for its own page requests:
  `PrefetchVirtualMemory` took 17.5 to 18.8 ms of its 24 to 25 ms in each verify window, with 20.5 GiB of free RAM at
  the start. Now the look-ahead queues its predictions, and 8 I/O threads read the predicted experts into the stage
  buffers with buffered `ReadFile` calls. On Windows this read-ahead is the default for the GGUF in place with a RAM
  copy. The output does not change. With 20.5 GiB free: write +9.0% (5 + 5 runs, 95% range +5.8 to +12.2%), and the
  synchronous reads from the file fell from 50 to 55 MB to 24 to 28 MB in each verify window. With about 23 GiB free
  (rule 5): write +2.8% (−7.6 to +12.1%), read +5.9%.
- **Question:** Can the predicted experts be read before their layer needs them, so that the decode does not wait for
  the file, with the same output?
- **Hypothesis:** The look-ahead's thread is slow because `PrefetchVirtualMemory` returns only after the reads (C1
  measures it). Worker threads that read the predictions into the stage buffers (the engine's Linux read-ahead,
  `set_io_prefetch` and `io_worker`) take the reads off the predictor and off the layer (C2).

## The changes

- **C1** (`0e718b0c5`): the routing prefetch statistics print the time of the look-ahead's warm calls. The
  look-ahead's thread runs on the E-cores with Windows' power throttling off (`place_decode_helper`): the CPU pool and
  the host thread hold the 6 P-cores, and a thread without an explicit QoS can run at a low clock.
  `STRATA_HELPER_PLACE=0` keeps the placement of the OS.
- **C2** (`dfc793941`, `9b6a0e8b8`): `set_io_prefetch` also starts the read-ahead workers on Windows, for the GGUF in
  place with a mapped file tier. The look-ahead queues its predicted experts (`io_enqueue`) instead of the page
  requests. Each worker reads an expert's three slices into its stage buffer with buffered, positional `ReadFile`
  calls on file handles of its own (`read_cached`), so that the layer finds the expert staged. The workers run on the
  E-cores too. The read-ahead starts after the startup's unbuffered reads, which close the mapping, and the look-ahead
  then predicts two layers ahead, as on Linux. It is the default with `--resident-experts`; `STRATA_IO_PREFETCH=0`
  turns it off.
- A buffered `ReadFile` puts the pages in the file cache, not in the engine's working set. A copy from the mapping
  takes one page fault after the other (about 1 GB/s for all threads, EXP-0024).

## Setup

- VagaStrata `main` (`1c98b1967`, the build of EXP-0024: A) and the builds of C1 and C2. RTX 5060 Laptop GPU 8 GB,
  Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS ([models.md](models.md)).
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K (`--resident-experts`, `--adapt-async 1 --adapt-swaps 96`,
  `STRATA_ROW_PF=4096`, `STRATA_FILE_RELEASE=1`).
- `vaga/bench.py`, one-shot, a 4,096-token prompt and 256 written tokens, greedy. The runs with 20.5 GiB free:
  `--pcie-frac 0` and `--stats`. The output check: also `--adapt-async 0` (see result 1). Rule 5: the run config as
  it is.
- Free RAM at the start: 23.0 to 23.2 GiB. For the start with 20.5 GiB, a small program held the difference.
- Labels `exp25-*` in [`data/bench.jsonl`](data/bench.jsonl). The runs with `STRATA_IO_PREFETCH=1` (`exp25-r20-ra`)
  and with the default (`exp25-r20-default`) run the same code.

## Results [V]

**1. The output.** 29 of the 30 runs gave the expected output: `8a02e36f018b` with `--pcie-frac 0` (as in EXP-0023
and EXP-0024), `3cffb54ce0f0` in the six runs of rule 5. One C1 run gave `471d0bd4c6fc`. The asynchronous adaptive
tier causes this: each verify window only asks if a swap round has finished (`a_ready`). When a round finishes one
verify window later, the GPU computes an expert that the CPU computed before, and the GPU rounds differently. C1
changes only the time of the look-ahead's thread. With `--adapt-async 0`, the build of EXP-0024 and the C2 builds
with and without the read-ahead gave `8a02e36f018b` (four runs, `exp25-id-*`).

**2. C1, 20.5 GiB free** (the order p0, p1, p1, p0):

| Placement | Write (tok/s) | Predictor (ms in each verify window) | Of it in the page requests (ms) | Layers skipped |
|---|---|---|---|---|
| the OS (`STRATA_HELPER_PLACE=0`) | 39.5, 44.2 | 24.1, 24.6 | 17.5, 17.9 | 351, 456 |
| the E-cores, no throttling | 42.2, 39.9 | 24.5, 25.3 | 17.6, 18.8 | 428, 412 |

- `PrefetchVirtualMemory` returns after the reads: it takes about 73% of the predictor's time. The prediction itself
  takes about 6 to 7 ms in each verify window (0.16 ms for each layer). The placement does not change the speed.

**3. C2, 20.5 GiB free** (A: the build of EXP-0024; B: the read-ahead; the order A, B, B, A, A, B, then A, B, B, A):

| | Write (tok/s) | Verify window (ms) | Host work before the pool (ms) | Synchronous file reads (MB; ms) | Lowest free RAM (GiB) |
|---|---|---|---|---|---|
| A | 43.9, 44.1, 42.4, 45.1, 42.9 | 48.9 to 52.0 | 17.8 to 20.1 | 50 to 55; 13.9 to 15.4 | 2.0 to 2.7 |
| B | 48.4, 48.6, 47.3, 46.6, 47.4 | 45.4 to 47.4 | 13.9 to 14.5 | 24 to 28; 6.1 to 6.8 | 2.4 to 3.0 |

- Write +9.0% (the change of the mean, 95% range +5.8 to +12.2%), the medians 43.9 and 47.4 tok/s. Read −6.8% (−17.8
  to +4.2%), within the noise: the 4K prompt is read in one chunk, and the read-ahead runs only in the decode.
- The predictor took 15.1 to 15.3 ms in each verify window, and it skipped 6 to 16 layers (A: 407 to 529).
- The workers read 8,034 to 9,414 experts ahead in each run, about 1.0 ms for each. The layers used 33 to 35% of them.
- The peak working set was 13.3 to 13.8 GiB (A: 13.6 to 14.2 GiB).

**4. Variants of the read-ahead, 20.5 GiB free:**

| Variant | Write (tok/s) | Experts read ahead | Used |
|---|---|---|---|
| two layers ahead, the top 10 of each token (the default) | 46.6 to 48.6 | 8,034 to 9,414 | 33 to 35% |
| one layer ahead (`STRATA_IO_PREFETCH_DEPTH=1`) | 43.4 | 5,354 | 46% |
| three layers ahead (`STRATA_IO_PREFETCH_DEPTH=3`) | 46.9 | 10,382 | 30% |
| the top 6 of each token (`STRATA_LOOKAHEAD_K=6`) | 46.9, 47.5 | 3,905, 3,952 | 48 to 49% |
| scheduled (`STRATA_IO_PF_SCHED=1`) | 40.7, 45.6 | 2,319, 2,387 | 60% |

- The lead time matters more than the waste: one layer ahead is too late.
- The top 6 of each token reads half as much at about the same speed (within the noise).
- The scheduler's budget and confidence bar admit too few reads here.

**5. About 23 GiB free:** the output check with `--adapt-async 0` (one run each): A 62.2, C2 without the read-ahead
63.1, with it 66.1 and 64.1 tok/s. The synchronous file reads fell from 7.4 to 2.8 MB in each verify window.

**6. Rule 5** (the run config as it is, 23.0 to 23.2 GiB free at the start, the order A, B, B, A, A, B):

| | Write (tok/s) | Read (tok/s) | Lowest free RAM (GiB) |
|---|---|---|---|
| A (`1c98b1967`) | 57.2, 56.6, 56.7 | 1,054, 1,252, 1,032 | 2.5 to 2.7 |
| B (`9b6a0e8b8`) | 58.3, 55.7, 60.2 | 1,061, 1,115, 1,252 | 2.2 to 2.9 |
| Change of the medians (95% range) | +2.8% (−7.6 to +12.1%) | +5.9% (−20.2 to +25.7%) | |

## Conclusion

- The read-ahead keeps the output and writes about 9% faster with about 20 GiB free at the start. With about 23 GiB
  free, it is not slower within the noise. It is the default in the daily build.
- Together with EXP-0024, the write speed with 20.5 GiB free is about 19% above that of the build of EXP-0023 [E: the
  product of two series, EXP-0024 +9.4% and EXP-0025 +9.0%].
- The decode still reads 24 to 28 MB from the file in each verify window (6 to 7 ms): the experts that the look-ahead
  did not predict. Two thirds of the reads ahead are not used.
- Next: fewer and surer predictions (a score threshold, the votes of the verify window's tokens), and a better
  predictor input (a mean residual change for each layer, [papers.md](papers.md)). Count the adaptive tier's swaps
  that read the file.
- For output checks, use `--adapt-async 0` with `--pcie-frac 0`.

## Switches added

- `STRATA_HELPER_PLACE`: `0` keeps the OS's placement of the look-ahead and the read-ahead workers (default 1: the
  E-cores, no power throttling). Time limit (decision D-009): 2027-01-02. Then remove the switch, or keep the
  placement as it is.
  Removed on 2026-12-21 (decision D-009): the helper threads always run on the E-cores without power throttling.
- `STRATA_IO_PREFETCH` (an engine switch from before) now also acts on Windows: `0` turns the read-ahead off, `1`
  turns it on outside the RAM copy mode.
