# EXP-0023: A prompt gives its mapped file pages back when RAM is short

> Since EXP-0028, no copy of an expert reads the mapped file on Windows, so the release of this page is removed.

- **Date:** 2026-12-18
- **Status:** done. The change is in the daily build (AGENTS.md rule 5 passed).
- **Result:** With `--resident-experts`, a prompt copies each expert outside the RAM copy out of the mapped model
  file, and before this change the pages stayed in the engine's working set until the prompt ended (4 to 6 GB). Now
  the engine trims them after each copy while less than 3 GiB of RAM is available, when the prompt plan says that the
  file set does not fit the page cache. The output does not change. With 20.5 GiB of free RAM at the start, the run no
  longer stops: the lowest free RAM was 2.1 GiB (before: below 1.5 GiB, [EXP-0022](EXP-0022-lossless-options.md)). With
  22.7 GiB free (3 + 3 runs): write −0.4% (95% range −5.1 to +5.8%), read −4.2% (−15.0 to +6.1%), the lowest free RAM
  2.5 to 2.9 instead of 1.7 to 1.8 GiB.
- **Question:** Can a prompt read the experts outside the RAM copy without the growth of the working set, with the
  same output and the same speed?
- **Hypothesis:** The prompt walks copy these experts from the mapping (`Stager` → `FileExpertSource::copy_blobs` →
  `copy_blob` → `copy_from_files`), and they never call `FileExpertSource::release`: the engine calls it only after
  the admissions into the VRAM tier, the swaps and the refill of the lent slots. A trim after each copy keeps the
  working set small. When the file set does not fit the page cache, these pages are read from the drive again in each
  pass anyway.

## The change

- `FileExpertSource::trim_mapped`: the page trim of `release` (`VirtualUnlock` on the whole pages of an expert's three
  slices), without the `STRATA_FILE_RELEASE` gate. `release` calls it when that switch is on.
- `FileExpertSource::set_prompt_release`: when on, `copy_blob` trims the pages of the expert that it copied, on a
  thread outside `DecodeScope` (the decode keeps its pages).
- `FileExpertSource::set_prompt_release_floor`: the trim runs only while the available RAM is below the floor
  (default 3 GiB; checked on every 8th copy of a thread).
- `generate.cpp`: the prompt plan turns the release on when the prompt's file set does not fit the page cache, and
  writes one line to the log.

## Setup

- VagaStrata `main` (`f2950150c`) and two commits of this change: `d75c42c70` (a trim after each copy) and
  `8d1811432` (the floor). A: the build of 2026.12.6 (`656ddf670`, the engine of 2026.12.7). RTX 5060 Laptop GPU 8 GB
  (driver 616.56), Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS
  ([models.md](models.md)).
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K (`--resident-experts`, `STRATA_FILE_RELEASE=1`).
- `vaga/bench.py`, one-shot, a 4,096-token prompt and 256 written tokens, greedy. For the output check: `--pcie-frac 0`
  and `--stats` (the output repeats). For rule 5: the run config as it is.
- Free RAM at the start: 21.8 to 22.8 GiB. For the start with 20.5 GiB, a small program held 2.1 to 2.2 GiB.
- Labels `exp23-*` in [`data/bench.jsonl`](data/bench.jsonl).

## Results [V]

**1. The output.** All runs with `--pcie-frac 0` gave the same output (`8a02e36f018b`, eight runs: both builds, both
forms of the change, 20.5 and 21.8 to 22.6 GiB at the start), and so did the six runs of rule 5 (`3cffb54ce0f0`). The
change does not touch the arithmetic: it only gives pages of the mapped file back to the OS.

**2. A trim after each copy, and the floor** (`--pcie-frac 0`, 22.6 GiB free at the start, the RAM copy 12.87 GiB):

| Label | Build | Lowest free RAM (GiB) | Peak working set (GiB) | Read (tok/s) | Write (tok/s) | Host reads in the decode (ms for each window) |
|---|---|---:|---:|---:|---:|---:|
| `exp23-id-old` (run 2) | A | 1.7 | 16.54 | 1,289 | 62.2 | 1.4 |
| `exp23-id-new` (run 2) | a trim after each copy (`STRATA_PROMPT_RELEASE=1`) | 2.6 | 15.51 | 1,168 | 59.8 | 2.7 |
| `exp23-id-floor` | the floor of 3 GiB | 3.0 | 15.21 | 1,268 | 60.8 | 2.1 |

- A trim after each copy made the prompt 9% and the decode 4% slower: the refill of the lent slots after the prompt
  and the decode read the trimmed pages again. The floor keeps the pages while RAM is free, and the lowest free RAM was
  the floor (3.0 GiB).

**3. A start with 20.5 GiB free:**

| Label | Build | Lowest free RAM (GiB) | Read (tok/s) | Write (tok/s) | Status |
|---|---|---:|---:|---:|---|
| `exp22-r20-base` ([EXP-0022](EXP-0022-lossless-options.md)) | A | 1.0 | | | stopped: low RAM |
| `exp23-r20-new` | a trim after each copy | 2.8 | 600 | 41.4 | ok |
| `exp23-r20-floor` | the floor of 3 GiB | 2.1 | 628 | 45.0 | ok |

- With this free RAM, the RAM copy is 10.8 to 11.0 GiB, and the decode reads 48 to 51 MB from the file in each window
  (12 to 15 ms): the write speed is low. The decode's reads also grow the working set, and with the floor they took the
  free RAM to 2.1 GiB, below the floor of the prompt.

**4. Rule 5** (the run config as it is, 22.7 GiB free at the start, the order A, B, B, A, A, B):

| | Write (tok/s) | Read (tok/s) | Lowest free RAM (GiB) | Peak working set (GiB) |
|---|---|---|---|---|
| A (`exp23-ab-old`) | 57.5, 56.9, 55.1 | 1,273, 1,234, 1,150 | 1.7 to 1.8 | 16.54 |
| B (`exp23-ab-new`) | 56.7, 56.8, 56.7 | 1,183, 1,122, 1,190 | 2.5 to 2.9 | 15.48 to 15.92 |
| Change of the medians (95% range) | −0.4% (−5.1 to +5.8%) | −4.2% (−15.0 to +6.1%) | | |

## Conclusion

- The change keeps the output and fixes the fall of free RAM below 1.5 GiB during a prompt with about 20 GiB free.
  With 22.7 GiB free, it is not slower within the noise, and it keeps about 1 GiB more RAM free. It is in the daily
  build.
- The floor matters: a trim after each copy costs 9% of the read speed when RAM is free.
- The decode's reads from the file are the next limit with about 20 GiB free: 12 to 15 ms of each window, and they
  grow the working set (step 2 of the work for about 20 GiB: read the next layer's experts ahead).
- Not covered: prompt chunks of 3,072 tokens or less let the CPU compute some experts directly from the mapped pages
  (the CPU share of prompt reading); those pages stay until the prompt ends.

## Switches added

- `STRATA_PROMPT_RELEASE`: `0` keeps the pages, `1` trims also when the file set fits. Unset: the prompt plan decides.
- `STRATA_PROMPT_RELEASE_FLOOR_GIB`: the floor (default 3; `0` trims after each copy).
- Time limit (decision D-009): 2027-01-01. Then keep the floor as a fixed value and remove both switches, or keep the
  floor as a documented setting.
- Removed on 2026-12-21 (decision D-009): the floor is a fixed value of 3 GiB, and the prompt plan alone decides
  when a prompt gives its pages back.
