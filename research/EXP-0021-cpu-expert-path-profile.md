# EXP-0021: The CPU expert path on the setup of EXP-0019: profile and settings

- **Date:** 2026-12-09
- **Status:** done (profile and settings). `STRATA_ROW_PF=4096` is in the run config (decision D-021). The code
  changes are the next step (below).
- **Result:** The rows of the CPU experts wait for RAM latency, not for compute. With `STRATA_ROW_PF=4096`, the rows
  phase reads 40 to 47 GB/s instead of 27 to 32 GB/s (1.4 to 1.5 times), and the output bits do not change. The CPU pool and the PCIe
  stream share the missed experts: with the faster pool, the GPU then waits for the PCIe stream. Row prefetch together
  with no PCIe share (`--pcie-frac 0`) gives 34.7 to 34.9 ms for each verify window instead of 36.0 to 36.9 ms. E-cores
  in the pool make it slower. Before each pool call, the host thread works alone for 2.6 to 3.3 ms of each window. When
  the experts outside the RAM copy are read directly from the SSD (a decision at the start, from the free RAM), the
  host works alone for 6.6 ms instead. The expert arena with a pin cap removes these reads: with 12 GiB pinned by need,
  the warm server at 256K writes 18.1% faster and reads 30.2% faster than with the RAM copy (result 8).
- **Question:** Where does the time of a verify window go on the setup of [EXP-0019](EXP-0019-kv-in-ram.md), and
  which settings make the CPU expert path faster without a code change?
- **Hypothesis:** The CPU expert pool is a large part of each window, and it reads RAM at about a quarter of the
  bandwidth ([EXP-0006](EXP-0006-where-the-time-goes.md)). Its kernels limit it. A better use of the P- and E-cores
  helps (Strata #8981: an E-core-only pool +17% on a Core Ultra 9 275HX with WSL2 [C]).

## Setup

- VagaStrata 2026.12.6 engine (`b854da4ff`, `q4_lite`, CUDA 13.0, sm_120). RTX 5060 Laptop GPU 8 GB (driver 616.56),
  Intel Core Ultra 7 251HX (P-cores: logical processors 0, 1, 6 to 9; E-cores: 2 to 5 and 10 to 17, in clusters of
  four), 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS ([models.md](models.md)).
- The run config of [docs/RUN.md](../docs/RUN.md) (KV cache in RAM, `--kv-resident 20480`, the draft layer of 2026-12-07
  with `--spec 3`, `--pool-affinity p-cores`, `STRATA_FILE_RELEASE=1`), with these changes:
  - `--max-context 131072 --resident-budget-gib 12.7 --expert-cache 1610`. Free RAM at the start was 22.8 to 23.5 GiB,
    and the 256K config needs about 24 GiB (AGENTS.md rule 8). At 128K the KV cache in RAM is 1.29 instead of 2.58 GiB.
    KV streaming keeps the same 20,480 cells of each QSA layer in VRAM, and the RAM copy (12.70 GiB) and the expert
    cache (1,610 slots) have the sizes of the 256K config. The lowest free RAM during a run was 3.8 to 4.3 GiB.
  - `--stats` and `STRATA_DIAG_POOL=1` (the pool's phase time, the busy time of the workers and the host).
  - From run 2 on: `STRATA_UNBUFFERED_LOAD=0` (see result 2).
- `vaga/bench.py`, one-shot, greedy, a 4,096-token prompt and 256 written tokens. Labels `exp21-*` in
  [`data/bench.jsonl`](data/bench.jsonl). A one-shot run reads prompts more slowly than the warm server (EXP-0016).
- The time of a window is the decode time divided by the verify windows ("rounds"). The pool, host and wait times
  come from the run summary of the engine (`verify window`, `pool multi`, `dispatch`, `expert tiers`).

## Results [V]

**1. Where a window goes** (run 2, `exp21-prof-buffered`; 114 windows, 2.25 tokens each, 35.95 ms each):

| Part | ms for each window | Share |
|---|---:|---:|
| The host waits for the GPU (`wait for rings`) | 13.6 | 38% |
| The CPU pool call | 10.7 | 30% |
| - the rows of the CPU experts (5 workers and the host) | 7.6 | |
| - the host alone before the rows (`jobs`: reads of the experts outside the RAM copy, the job list) | 2.7 | |
| - plan and activation quantization | 0.4 | |
| The draft layer | 4.5 | 13% |
| The adaptive tier | 3.2 | 9% |
| Other (head, sampling, n-gram table) | 3.9 | 11% |

- The CPU computes 2.98 distinct experts (3.69 routed) in each layer of a window; the PCIe stream 2.29. The rows phase
  reads 26.8 GB/s. The workers are busy 90% of the rows phase.

**2. The experts outside the RAM copy.** The RAM copy holds 8,002 of the 8,630 experts that the expert cache does not
hold; the other 628 (1.0 GiB) are read from the model file. At the start, the engine reads them through the file cache
only if the free RAM is at least 4 GiB more than the 3.6 GiB of experts outside the RAM copy (`experts_unbuffered`,
`engine/src/core/pinned.cu`). In run 1, 7.1 GiB was free after the RAM copy, so the engine read them directly from the
SSD:

| Run | Read mode | Reads from the file | Pool call | Window | Write (tok/s) | Read (tok/s) |
|---|---|---:|---:|---:|---:|---:|
| 1 `exp21-prof-base` | directly from the SSD (the start's decision) | 6.6 ms, 1.18 GB/s | 15.6 ms | 40.0 ms | 58.7 | 981 |
| 2 `exp21-prof-buffered` | through the file cache (`STRATA_UNBUFFERED_LOAD=0`) | 1.3 ms, 5.53 GB/s | 10.7 ms | 36.0 ms | 62.5 | 1,180 |

- With the read directly from the SSD, the host alone reads for 6.6 ms of each window, and the workers wait. The refill of
  the prompt's borrowed slots took 1,834 instead of 989 ms.
- The 256K config with about 24 GiB free at the start is near the limit of this rule [E]. The records of EXP-0019 show
  reads through the file cache ([LIMITATIONS.md](../docs/LIMITATIONS.md)).

**3. The GPU in a window** (run 3, `STRATA_VERIFY_PROFILE=1 STRATA_SPEC_T_CYCLE=1,2,3`: fixed window widths, for the
measurement only). The expert part of all 40 layers, in ms for each window:

| Window width | GPU computes its cache hits | GPU waits for the PCIe stream | GPU computes the PCIe experts | GPU waits for the CPU | Other GPU work | GPU total |
|---|---:|---:|---:|---:|---:|---:|
| 1 token | 1.86 | 2.16 | 0.35 | 1.41 | 11.4 | 17.2 |
| 2 tokens | 2.57 | 4.44 | 0.51 | 2.22 | 12.6 | 22.4 |
| 3 tokens | 3.26 | 6.36 | 0.64 | 3.72 | 13.4 | 27.3 |

- The GPU computes its cache hits while the CPU pool runs. Then it waits for the PCIe stream, and then for the CPU. Thus
  the PCIe stream and the CPU pool are two parallel paths for the missed experts, and the slower path sets the time.
- "Other GPU work" holds the attention, the projections, the hyper-connections, the head, the combine of the expert
  results and the waits for the plan.

**4. Gate/up and down** (run 4, `STRATA_POOL_DEP=0`, which splits the two phases; the output is that of run 1): gate/up
4.82 ms, down 2.77 ms for each window. Per byte, the Q4_K down rows are about 8% slower than the IQ4_XS gate/up rows [E].

**5. Settings** (one-shot runs with the setup of run 2; five P-core workers and the host unless noted). "Window" is ms
for each verify window. "Rows" is the rows phase of the pool. "Host waits" is the wait for the GPU.

| Label | Change | Window | Pool | Rows | Jobs | Rows GB/s | Host waits | CPU experts | PCIe experts | Output |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `exp21-scr-base1` | none | 36.90 | 11.20 | 7.76 | 2.97 | 27.2 | 13.82 | 3.10 | 2.40 | `b28da6f1e2e0` |
| `exp21-scr-base2` | none | 35.95 | 10.48 | 7.30 | 2.85 | 28.5 | 13.69 | 3.05 | 2.35 | `f130b3909f28` |
| `exp21-scr-rowpf4k` | `STRATA_ROW_PF=4096` | 35.48 | 8.33 | 5.18 | 2.81 | 40.1 | 15.21 | 3.05 | 2.35 | `f130b3909f28` |
| `exp21-scr-rowpf16k` | `STRATA_ROW_PF=16384` | 35.62 | 8.48 | 5.61 | 2.55 | 36.1 | 15.21 | 2.97 | 2.28 | `d9115400abde` |
| `exp21-scr-pf4k-pcie030` | row prefetch, `--pcie-frac 0.3` | 35.55 | 11.98 | 8.61 | 3.06 | 38.1 | 11.50 | 4.82 | 1.28 | `38ac839b1527` |
| `exp21-scr-pf4k-pcie000` | row prefetch, `--pcie-frac 0` | 34.85 | 12.56 | 8.84 | 3.29 | 45.3 | 10.49 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-pcie0-rep` | the same | 34.72 | 12.09 | 8.54 | 3.19 | 46.9 | 10.46 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pcie0-nopf` | `--pcie-frac 0`, no row prefetch | 38.64 | 16.42 | 12.68 | 3.42 | 31.6 | 10.22 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pcie0-nopf-rep` | the same | 38.88 | 16.69 | 12.94 | 3.46 | 30.9 | 10.22 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-ecores` | row prefetch, 12 workers on the E-cores | 41.07 | 14.56 | 10.19 | 3.80 | 20.2 | 13.77 | 2.99 | 2.31 | `d9115400abde` |
| `exp21-scr-pf4k-allcores` | row prefetch, 17 workers on all cores | 44.87 | 14.84 | 11.06 | 3.31 | 19.2 | 15.37 | 3.10 | 2.40 | `b28da6f1e2e0` |
| `exp21-scr-pf4k-pcie0-iqpf4k` | row prefetch, `--pcie-frac 0`, `STRATA_IQ_PREFETCH=4096` | 35.13 | 12.02 | 8.27 | 3.42 | 48.4 | 10.81 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-pcie0-t0` | row prefetch, `--pcie-frac 0`, `STRATA_ROW_PF_HINT=0` | 35.76 | 13.67 | 9.87 | 3.48 | 40.6 | 10.40 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-pcie0-cold1` | row prefetch, `--pcie-frac 0`, `STRATA_COLD_OVERLAP=1` | 38.09 | 16.13 | 8.93 | 6.84 | 44.8 | 10.36 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-pcie0-cold1-rep` | the same | 39.45 | 17.34 | 9.81 | 7.19 | 40.8 | 10.32 | 5.87 | 0 | `60b0cbaf3916` |
| `exp21-scr-pf4k-pcie0-async` | row prefetch, `--pcie-frac 0`, `--adapt-async 1` | 34.89 | 12.07 | 8.52 | 3.17 | 47.0 | 10.63 | 5.87 | 0 | `60b0cbaf3916` |

- **Output bits.** With `--pcie-frac 0`, all eight runs gave the same output, with and without the row prefetch. The
  prefetch requests memory and does not change the arithmetic. With the PCIe share of the start (0.55), two runs with
  the same settings gave different outputs (`exp21-scr-base1` and `-base2`): the adaptive tier and the PCIe share move
  experts between the GPU and the CPU, which round differently ([LIMITATIONS.md](../docs/LIMITATIONS.md)).
- **The write speed of one prompt.** The runs with `--pcie-frac 0` wrote another text, with 2.05 instead of 2.37
  tokens for each window. Their write speed (58.3 to 59.0 tok/s) is therefore lower than that of the base runs (63.7
  and 65.3 tok/s), although their windows are faster. One prompt cannot show if this is chance or an effect of the CPU
  arithmetic. The window time measures the CPU path.
- `--adapt-async 1` is off in one-shot runs (it needs `--serve`); this row is a repeat. `STRATA_COLD_OVERLAP=1` reads the
  experts outside the RAM copy on background threads directly from the SSD (1.1 GB/s), which doubles the host's time.

**6. The warm server** (`vaga/bench_warm.py`, the run config with the changes of the setup above, sessions in the
order A, B, B, A, labels `exp21-warm-nopf` and `exp21-warm-pf4k` in
[`data/bench_warm.jsonl`](data/bench_warm.jsonl); A sets `STRATA_ROW_PF=0`, B `STRATA_ROW_PF=4096`):

| Setup | Sessions | Write (tok/s), mean of 6 | Read (tok/s), mean of 6 | Drafts accepted |
|---|---:|---:|---:|---:|
| A: no row prefetch | 2 | 63.2 (sd 3.3) | 1,617 (sd 13) | 56% |
| B: `STRATA_ROW_PF=4096` | 2 | 64.1 (sd 2.1) | 1,628 (sd 15) | 54% |
| Change of B against A | | +1.4% (95% range −23.9 to +26.7%) | +0.7% (−3.3 to +4.7%) | |

- Not slower, and within the noise, as the window times of result 5 predict for the PCIe share of the start.

**7. The host's work before the pool call** (`jobs`). One-shot runs with the run config (now with the row prefetch),
`--pcie-frac 0`; all seven runs gave the same output (`60b0cbaf3916`):

| Label | Change | Window (ms) | Jobs (ms) |
|---|---|---:|---:|
| `exp21-jobs-base` | none | 37.33 | 4.33 |
| `exp21-jobs-nopvm` | `STRATA_FETCH_PVM=0` | 41.21 | 8.41 |
| `exp21-jobs-fetch1` | `STRATA_FETCH_THREADS=1` | 35.90 | 3.38 |
| `exp21-jobs-nopvm-fetch1` | both | 41.57 | 7.36 |
| `exp21-jobs-fetch1-rep` | `STRATA_FETCH_THREADS=1` | 38.47 | 4.00 |
| `exp21-jobs-base-rep` | none | 37.94 | 4.15 |
| `exp21-jobs-fetch2` | `STRATA_FETCH_THREADS=2` | 35.37 | 3.65 |

- The host's time is the read of the experts outside the RAM copy (`fill_many`). Without `PrefetchVirtualMemory`
  (`STRATA_FETCH_PVM=0`) it doubles: the reads still reach the SSD. The number of copy threads has no clear effect.
- The same output gave windows of 35.4 to 38.5 ms in these runs, against 34.7 to 34.9 ms earlier in the day. The state of
  the file cache changes the read time [E].

**8. The expert arena instead of the RAM copy.** Without `--resident-experts`, the engine copies all experts (16.25 GiB)
from the GGUF into RAM at the start (the "expert arena"). `STRATA_ARENA_PIN_GIB=N` page-locks at most N GiB of it for
the GPU; the rest is locked in the working set. Then no expert is read from the file during decode, and the refill of
the prompt's borrowed slots comes from RAM. (EXP-0002 rejected the arena because it page-locked all 16 GiB.)

| Labels | Context, PCIe share | Mode | Window (ms) | Write (tok/s) | Read (tok/s) | PCIe experts per layer | Lowest free RAM (GiB) |
|---|---|---|---:|---:|---:|---:|---:|
| `exp21-ab-copy1`, `-copy2` | 128K, none | RAM copy | 37.38, 35.08 | 54.8, 58.4 | 1,228, 1,468 | 0 | 4.5, 5.2 |
| `exp21-ab-arena1`, `-arena2` | 128K, none | arena, 7 GiB pinned | 30.84, 28.81 | 66.4, 71.1 | 1,759, 1,920 | 0 | 3.7, 4.1 |
| `exp21-256-copy1`, `-copy2` | 256K, none | RAM copy | 37.78, 36.96 | 54.2, 55.4 | 1,216, 1,248 | 0 | 3.2, 4.2 |
| `exp21-256-arena1`, `-arena2` | 256K, none | arena, 7 GiB pinned | 29.55, 31.20 | 69.3, 65.6 | 1,855, 1,856 | 0 | 2.5, 2.7 |
| `exp21-256-copy-auto1`, `-auto2` | 256K, of the start | RAM copy | 38.47, 40.11 | 52.8, 50.7 | 1,368, 1,283 | 2.41 | 3.7, 3.7 |
| `exp21-256-arena-auto1`, `-auto2` | 256K, of the start | arena, 7 GiB pinned | 31.16, 29.96 | 67.3, 70.0 | 1,891, 1,892 | 1.30 | 2.9, 3.0 |
| `exp21-256-arena12need-auto1`, `-auto2` | 256K, of the start | arena, 12 GiB pinned by need | 31.58, 31.92 | 75.1, 74.3 | 1,900, 1,911 | 2.51, 2.54 | 3.1, 3.6 |

- With no PCIe share, the arena and the RAM copy gave the same output (`60b0cbaf3916`): the arena does not change the
  arithmetic. The host's work before the pool call falls from 3 to 4 ms to 0.02 ms, and the refill after the prompt from
  1.0 to 1.8 s to 0.11 s.
- Only the page-locked part of the arena can go over PCIe. With 7 GiB pinned in layer order, fewer experts go over PCIe
  (1.30 instead of 2.41 for each layer), so more of the expert work uses the CPU arithmetic, which is less precise
  (EXP-0012). With `STRATA_PIN_BY_NEED=1` and 12 GiB, the arena pins the experts that the expert cache does not hold
  first (11.69 GiB, 85% of them; 34 of 40 layers have a PCIe share): 2.51 to 2.54 experts go over PCIe, near the 2.41
  of the RAM copy. The runs with the PCIe share wrote other texts, with 2.03 to 2.41 tokens for each window, so their
  write speeds do not compare directly; the warm server below does.

The warm server (`vaga/bench_warm.py`, the run config of docs/RUN.md at 256K, 2 + 2 sessions, the order A, B, B, A):

| A | B | Write A, B (tok/s) | Read A, B (tok/s) | Change of B (95% range) | Drafts accepted | Lowest free RAM A, B (GiB) |
|---|---|---|---|---|---|---|
| RAM copy (`exp21-warm256-copy`) | arena, 7 GiB pinned (`exp21-warm256-arena7`) | 62.1, 70.1 | 1,572, 1,984 | write +12.8% (+1.5 to +24.1), read +26.2% (+16.0 to +36.4) | 50%, 52% | 3.4 to 3.6, 3.3 to 3.6 |
| RAM copy (`exp21-warm256-copy-b`) | arena, 12 GiB pinned by need (`exp21-warm256-arena12need`) | 64.6, 76.3 | 1,590, 2,070 | write +18.1% (+15.1 to +21.0), read +30.2% (+28.4 to +32.0) | 53%, 53% | 3.7 to 3.9, 4.0 to 4.2 |

- A 12K-token prompt (one-shot, one run each): RAM copy read 1,708 tok/s and wrote 54.0 tok/s; the arena with 12 GiB
  pinned by need read 2,128 tok/s and wrote 70.9 tok/s (`exp21-12k-copy`, `exp21-12k-arena12need`).
- Free RAM: the arena needs 16.25 GiB more than the engine's other memory. `--ram-keep-gib K` uses it only if K GiB of
  RAM stay available after it. Otherwise, after a wait of 20 s, the engine reads the experts from the file with an
  automatic RAM copy (`exp21-256-arena-fallback`: with `--ram-keep-gib 8` the copy was 11.24 GiB under the safety
  headroom of 8 GiB; with `STRATA_RESIDENT_HEADROOM_GIB=4`, 15.28 GiB). With about 25 GiB free at the start, 20.3 GiB was
  available when the arena was made.

## Conclusion

- **The CPU rows wait for RAM latency.** The hardware prefetcher stops at each 4 KiB page, and the dot kernels request
  only a few blocks ahead. `STRATA_ROW_PF=4096` (prefetch into L2 one 4 KiB step ahead, in the loops for one token)
  makes the rows phase 1.4 to 1.5 times faster, with the same output bits. 16 KiB is worse, and L1 (`STRATA_ROW_PF_HINT=0`)
  is worse. EXP-0006 read 22 GB/s for the same reason.
- **The CPU pool and the PCIe stream are one balance.** With the faster pool, the GPU waits for the PCIe stream, and the
  window becomes only 1 to 4% faster. With no PCIe share as well, the window is 4.5% faster than the base runs. Without the
  row prefetch, no PCIe share is slower (38.6 to 38.9 ms). ik_llama.cpp #3095 and Basalt 0.7.2 report the same
  contention of a PCIe copy and the CPU experts [C] ([papers.md](papers.md)).
- **Keep the pool on the P-cores.** On Windows on this laptop, E-cores in the pool halve the rows phase rate (19 to
  20 GB/s against 40 GB/s). The E-core result of Strata #8981 (WSL2) does not apply here.
- **The host works alone before each pool call** (`jobs`: 2.6 to 3.3 ms of each window, with the experts outside the RAM
  copy read through the file cache). This is the next target. `STRATA_COLD_OVERLAP=1` is not the solution on Windows.
- **The read mode of the experts outside the RAM copy is fragile.** With less free RAM at the start, the engine reads
  them directly from the SSD: 4 ms more for each window and a 17% slower prompt read (one run each).
- **Precision is not measured here.** `--pcie-frac 0` moves the experts of the PCIe share from the GPU arithmetic (one
  activation scale for each 32 values) to the CPU arithmetic (one scale for each 256 values). The GPU arithmetic gave a
  2.5% lower perplexity ([EXP-0012](EXP-0012-precision-of-the-paths.md)). Measure the quality before the run config
  changes it.
- EXP-0006 is corrected: the GPU computes its cache hits while the pool runs.
- **The expert arena is the larger lever.** It removes the reads of the experts outside the RAM copy (the host's work
  before the pool call and the read mode problem) and the refill from the file after a prompt. With 12 GiB pinned by need,
  the warm server writes 18% faster and reads 30% faster than with the RAM copy, with the same arithmetic, about the same
  share of experts over PCIe, the same draft acceptance and a little more free RAM. A run config for it: no
  `--resident-experts`, `--ram-keep-gib 3`, `STRATA_ARENA_PIN_GIB=12`, `STRATA_PIN_BY_NEED=1`, and
  `STRATA_RESIDENT_HEADROOM_GIB=4` for the fallback.

## Next steps

1. Done on 2026-12-09: `STRATA_ROW_PF=4096` is in the run config of [RUN.md](../docs/RUN.md) (result 6, decision
   D-021). Open: make it the default for CPUs without AVX-512, and add it to the loops for two or more tokens (the
   Q4_K down rows have no prefetch there).
2. The expert arena (result 8) needs about 24 GiB of free RAM at the start, so the run config of RUN.md keeps the RAM
   copy mode. In that mode, the host's work before the pool call and the read mode of the experts outside the RAM copy
   stay open. Look for a mode that keeps more experts in RAM with less free RAM at the start.
3. Measure the arena with no PCIe share (`--pcie-frac 0`) after the precision change (step 4).
4. Precision: one activation scale for each 32 values on the CPU, measured with the paired yardstick test against today
   and against experts on the GPU. Then measure `--pcie-frac 0` with it.
5. Kernel ports with the same output bits: the AVX-VNNI tier of Strata #7199, the scales in registers of #8693, and
   the multi-token Q4_K down rows of Basalt #955.

## Switches added

- None. The experiment used existing switches: `STRATA_ROW_PF`, `STRATA_ROW_PF_HINT`, `STRATA_IQ_PREFETCH`,
  `STRATA_COLD_OVERLAP`, `STRATA_UNBUFFERED_LOAD`, `STRATA_POOL_DEP`, `STRATA_DIAG_POOL`, `STRATA_VERIFY_PROFILE`,
  `STRATA_SPEC_T_CYCLE`, `--pcie-frac`, `--pool-cores`, `--adapt-async`.
