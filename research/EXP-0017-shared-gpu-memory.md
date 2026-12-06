# EXP-0017: The RAM copy and the shared GPU memory pool

- **Date:** 2026-12-06
- **Status:** done
- **Question:** Why does the server not start with much free RAM ([EXP-0016](EXP-0016-warm-benchmark-resolution.md)),
  and how large can the page-locked RAM copy be on this laptop?
- **Hypothesis:** The RAM copy fills the GPU's shared WDDM segment (upstream #3725), and upstream's cut works only
  with two or more GPUs.
- **Result:** Yes, and the limit is wider than one GPU: all GPUs of the laptop share one pool of 18,311 MiB. The
  engine's DXGI budget (17.13 GiB) does not count the 1.4 GiB that the desktop uses on the integrated GPU. The fix
  reads the pool and also cuts the whole copy. The server now starts with much free RAM. Its RAM copy is 15.04 GiB,
  and it writes 19% faster than the old engine with a 14 GiB budget.

## Setup

- VagaStrata `4757630f9` (the fix) and 2026.12.3 (`2f176fe74`, the copy `vagastrata-2026.12.3.exe`). RTX 5060 Laptop
  GPU 8 GB, Intel Core Ultra 7 251HX with its integrated GPU (the desktop), 32 GB DDR5-5600, Windows 11.
  Qwen4-35B-A3B UD-IQ4_XS (the whole RAM copy: 16.14 GiB).
- The daily 256K run config. Free RAM at the start: 22.3 to 22.7 GiB (large programs closed). The RAM-limited check:
  18.6 GiB (a test process held 4 GiB).
- The shared GPU memory of each process and of each adapter: the Windows counters
  `\GPU Process Memory(*)\Shared Usage` and `\GPU Adapter Memory(*)\Shared Usage`, one sample each second. The pool:
  `dxdiag` gives "Shared Memory: 18311 MB" for each adapter (the NVIDIA GPU, the integrated GPU and a virtual
  display).
- Each start: `vaga/server_check.py` with a 31,263-token prompt, then the next turn on it.

## Results [V]

**Where the limit is:**

| Run | Engine | RAM copy | Engine's shared memory, peak | All adapters, peak | Start |
|---|---|---:|---:|---:|---|
| EXP-0016, first try | 2026.12.3 | 16.14 GiB | not sampled | not sampled | fails: the token ID buffer (`cudaMalloc`, out of memory) |
| m1 | the fix with the DXGI budget only, 2 GiB margin | 14.73 GiB | 15,995 MiB | 17,430 MiB | ok, 7 of 7 checks |
| m2 | the fix with the DXGI budget only, 1 GiB margin | 15.73 GiB | 16,893 MiB | 18,311 MiB | fails: pinned-memory-exhausted |
| m3 | the fix with the pool, 1 GiB margin | 15.04 GiB | 16,309 MiB | 17,786 MiB | ok, 7 of 7 checks (31K prompt at 1,076 tok/s) |

- Before the copy, the engine used 0.40 GiB of shared GPU memory. After the copy, it mapped 0.49 GiB more (the
  buffers of the prompt path). A 31K-token prompt did not add to it.
- The desktop's adapter used 1.42 to 1.48 GiB the whole time.
- m2 failed when the sum of all adapters reached exactly 18,311 MiB: the pool size that `dxdiag` gives. The engine's
  DXGI budget (17.13 GiB) does not count the other adapter's use.

**The fix** (`engine/src/core/expert_source.cpp`, `engine/src/platform/memory.cpp`):

- The room for the copy is the smaller of two values: the DXGI budget minus the engine's own use, and the pool size
  minus the use of all adapters (the counters above, read through PDH).
- One GPU keeps 1 GiB of the room for the later buffers (0.49 GiB measured). Two or more GPUs keep upstream's 2 GiB.
  `STRATA_WDDM_SHARED_RESERVE_MIB` still sets the value.
- The cut works with one GPU too, and also for the whole copy. A whole copy that does not fit fails its check, and the
  soft resident mode (#467) keeps the hottest experts that fit. The rest are read from the model files.

**Speed** (`vaga/bench_warm.py`: A, B, B, A, A, B; 2 warm-up and 6 measured requests in each session; 4,139 prompt
tokens and 128 written tokens; labels `fix-a-old-b14` and `fix-b-new` in [`data/bench_warm.jsonl`](data/bench_warm.jsonl)):

| Setup | RAM copy | Write (tok/s) | Read (tok/s) | Drafts accepted |
|---|---:|---:|---:|---:|
| A: 2026.12.3 with `--resident-budget-gib 14` | 14.00 GiB | 38.9 (sd 0.9) | 1,063 (sd 18) | 70% |
| B: the fix, the daily config | 15.02 to 15.04 GiB | 46.4 (sd 1.0) | 1,104 (sd 7) | 68% |
| Change of B against A | | +19.3% (95% range +14.0 to +24.7%) | +3.9% (+0.1 to +7.7%) | |

- Each B session wrote faster than each A session (45.7 to 47.5 against 38.2 to 39.9 tok/s). The free RAM, the GPU
  temperatures and the SM clocks were the same.
- [E] With 1.04 GiB more in the RAM copy, half as many expert reads go to the model file: 1.10 GiB of experts are
  outside the copy, against 2.14 GiB.

**The RAM-limited case** (a test process held 4 GiB; 18.6 GiB of free RAM at the start): the fix made a copy of
11.98 GiB, and 2026.12.3 one of 12.06 GiB. Both took the available RAM minus 4.25 GiB (16.23 and 16.31 GiB available
at that moment). The pool did not cut. So the fix changes nothing when the free RAM limits the copy.

**Output:** the yardstick (the decode path, the setup of [EXP-0012](EXP-0012-precision-of-the-paths.md): no draft
layer, a 14 GiB RAM copy, no page-locking, `--pcie-frac 0`) gave a result file that is byte-identical to that of
2026.12.3 ([EXP-0015](EXP-0015-ports-0.2.28.md)) and to the reference of EXP-0010 and EXP-0012: top-1 agreement 100%,
KL 0, perplexity 6.417. The fix changes no compute path. In the daily setup, the answers change only as with any
other size of the RAM copy (decision D-015).

## Conclusion

- The daily server starts with much free RAM, and it is faster than with a fixed budget. The fix is in the daily
  build.
- This laptop cannot page-lock the whole copy (16.14 GiB): the pool (17.88 GiB) minus the desktop (about 1.4 GiB)
  minus the engine's 0.9 GiB leaves about 15.6 GiB, and the fix keeps 0.5 GiB of it free.
- The size of the RAM copy changes the write speed much: 1.04 GiB more gave +19%. More experts in RAM is a lever.

## Next step

- More experts in the RAM copy: measure the cost of the 4 GiB RAM headroom and of the uniform expert profile
  (docs/ROADMAP.md, "Next").

## Switches added

- None. Upstream's `STRATA_WDDM_SHARED_RESERVE_MIB` now also sets the margin of one GPU (1 GiB by default).
