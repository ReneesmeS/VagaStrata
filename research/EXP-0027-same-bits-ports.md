# EXP-0027: Ports with the same output bits: zero copy on Windows, AVX2 scales in registers, the row prefetch default

- **Date:** 2026-12-21
- **Status:** done. The changes are in the daily build (AGENTS.md rule 5 passed).
- **Result:** With the GGUF in place on Windows, the CPU pool now reads the experts outside the RAM copy directly from
  the mapped model file (upstream #8076). Before, the host copied each of them into a stage buffer before the pool call.
  With the three changes together and about 20 GiB of free RAM at the start, one-shot runs of the run config write 11%
  faster (five pairs of runs: each pair faster, 95% range +1.3 to +21.5%). With a fixed RAM copy of 11 GiB, the zero
  copy alone gives +7.8%, and the CPU pool call takes 3.0 ms less of each verify window. The AVX2 scales of #8693 make
  the gate and up rows about 4% faster, too little for the write speed. All builds give the same output.
- **Question:** Do the zero-copy path of upstream #8076, the AVX2 part of #8693 and the row prefetch as the engine's
  default make the engine faster on this laptop, with the same output bits?
- **Hypothesis:** On Windows the zero-copy path of the GGUF in place never runs: `claim_todo` admits an expert only
  after a residency query that only Linux has ([upstream.md](upstream.md)). Thus the host copies each expert outside
  the RAM copy into a stage buffer before each pool call: 2.6 to 3.3 ms of each window with about 23 GiB free
  ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)), more with about 20 GiB. #8076 measured decode +39.7% on an RTX
  5060 Laptop with 24 GB of RAM [C].

## The changes

- **s1** (`891855fe4`): the `dot_avx2.cpp` part of upstream #8693 (arnavprabhu). The Q4_K, Q5_K and IQ4_XS dots
  broadcast the 6-bit scales from a register instead of a store and a reload. The values and the order of the sums
  do not change.
- **s2** (`818edcf87`): upstream #8076 (chant170214). `zc_file_defaults()` is true on Windows for the mapped GGUF in
  place, so `STRATA_COLD_OVERLAP` is 4 (zero copy) by default, as on Linux. `claim_todo` admits each expert outside
  the RAM copy that the read-ahead did not stage, and one `PrefetchVirtualMemory` call asks for the pages of the
  layer's zero-copy experts. `STRATA_COLD_OVERLAP=0` gives the copy path again.
- **s3** (`99483711b`): `STRATA_ROW_PF` unset means 4096 bytes on an x86 CPU with AVX2 and without AVX-512, as the
  run config of [docs/RUN.md](../docs/RUN.md) sets it (decision D-021); else 0. The run config does not change.

## Setup

- RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS
  ([models.md](models.md)). s0: the build of `2ce9caf2f` (the daily build before this experiment).
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K. `vaga/bench.py`, one-shot, a 4,096-token prompt and 256
  written tokens, greedy.
- Fixed runs: `--pcie-frac 0` and `--adapt-async 0` (the same output each time). Fixed runs with a fixed RAM copy:
  also `--resident-budget-gib 11` and `STRATA_UNBUFFERED_LOAD=0`, so that the experts outside the copy stay mapped.
- Free RAM at the start: 19.8 to 21.6 GiB (the free RAM of the machine at that time; no program held RAM).
- Labels `exp27-*` in [`data/bench.jsonl`](data/bench.jsonl). The window times come from the engine's summary.

## Results [V]

**1. The output.** All fixed runs of s0, s1, s2 and s3 gave `8a02e36f018b`, the output of the fixed runs of EXP-0023 to
EXP-0026: the changes keep the bits. The CPU tests of the engine also pass with the three changes (`vaga\test_cpu.cmd`:
195 tests, 185 passed and 10 skipped). Among them are `dot_avx2_verify` and `quant_parity`: they compare the AVX2 dots
with ggml, bit for bit.

**2. Fixed runs with a RAM copy of 11 GiB** (in each run, the decode read 28,795 experts from the RAM copy and 7,214
from the file):

| Build | Write (tok/s) | CPU pool call (ms/window) | Host work before the pool ("jobs", ms/window) | Gate and up rows (ms/window) | Copies from the file (MB/window) |
|---|---|---|---|---|---|
| s0 | 50.7 | 21.6 | 10.5 | 10.9 | 23.3 |
| s1 (+ #8693 scales) | 50.8 | 21.4 | 10.6 | 10.4 | 23.3 |
| s2 (+ #8076 zero copy) | 54.8 | 18.4 | 6.6 | 11.6 | 1.5 |

- The zero copy (s1 to s2) removes most of the host's copies (23.3 to 1.5 MB in each window) and 3.0 ms of each pool
  call: write +7.8%. The MB count only copies: the pool still reads the other experts, from the mapped pages. The rows
  read the mapped pages a little slower (11.6 instead of 10.4 ms).
- The scales in registers make the gate and up rows 4% faster; the write speed does not change within one run.

**3. Fixed runs with the RAM copy of the run config** (19.96 to 20.5 GiB free at the start, one run each): s0 36.6, s1
42.2, s2 49.1 and s3 46.2 tok/s. The RAM copy served 25,685 to 28,300 expert reads: its size differed from run to run,
so these runs do not separate the changes.

**4. Rule 5: the run config as it is** (s0 against s3, the order A, B, B, A, A, B, B, A, A, B; 19.8 to 21.5 GiB free
at the start, the lowest free RAM 2.0 to 2.7 GiB):

| | Write (tok/s) | Read (tok/s) |
|---|---|---|
| A (s0) | 44.0, 41.0, 44.2, 46.5, 56.9 | 499, 534, 515, 852, 956 |
| B (s3) | 45.5, 47.1, 54.8, 50.4, 60.0 | 487, 570, 598, 608, 911 |

- B was faster in each of the five pairs: the ratios 1.04, 1.15, 1.24, 1.08 and 1.05, a mean of +11.0% (95% range +1.3
  to +21.5%; the geometric mean of the ratios, and a t interval over their logarithms). The medians: 44.2 against 50.4
  tok/s (+14.1%). The read speed did not change: −3.8% in pairs (−23.5 to +20.9%). The free RAM rose during the runs
  (20.0 to 21.5 GiB), and both builds wrote faster with it: thus the pairs give the better comparison.
- The host's work before the pool call fell in four of the five pairs (for example 19.7 to 12.8 and 15.8 to 7.8 ms
  in each window).

**5. The warm server** (`vaga/bench_warm.py`, a 4,139-token prompt and 128 written tokens, 6 requests after 2 warm-up
requests, 20.5 to 21.4 GiB free at the start; labels `exp27-warm-*` in `data/bench_warm.jsonl`). The session means:

| Build | Write (tok/s) | Read (tok/s) | Lowest free RAM (GiB) |
|---|---|---|---|
| s0 | 60.6, 66.9, 68.6, 65.5 | 1,703, 1,708, 1,695, 1,665 | 1.6 to 1.9 |
| s3 and the statistics of `482f356fa` | 66.3, 73.8, 61.7 | 1,679, 1,695, 1,695 | 1.6 to 1.8 |

- Write +2.9% (95% range −23 to +29%): no proven gain. The read speed is the same.
- The adaptive tier of a warm server has moved the experts that the text needs into the RAM and the VRAM, so few come
  from the file [E]. Thus the zero copy helps most in the first requests after a start.
- One more session of the new build ended in its second warm-up request, with no error in its logs: probably the RAM
  limit of the tool (1.5 GiB) [E]. With both builds, a start with 20 to 21 GiB free is close to this limit.

## Conclusion

- The zero-copy path works on Windows and keeps the output. With about 20 GiB of free RAM, it is the largest gain of
  the three changes. All three are in the daily build.
  On the warm server, the gain is not proved (result 5).
- With about 23 GiB of free RAM, fewer experts are outside the RAM copy, so the gain is smaller there [E]. It was not
  measured: the machine had only 20 to 21.5 GiB free.
- `STRATA_COLD_OVERLAP=1` (background copies, [EXP-0024](EXP-0024-lookahead-start.md)) stays slower on Windows. Mode
  4 has no background threads: the pool's own threads read the mapped pages after one prefetch call for the layer.

## Switches added

None. `STRATA_COLD_OVERLAP` and `STRATA_ROW_PF` are engine switches from before; the default of the first changes on
Windows, the default of the second on x86 CPUs with AVX2 and without AVX-512 (decision D-024).
