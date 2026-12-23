# EXP-0022: Options without a loss of quality, and the run config with about 20 GiB of free RAM

- **Date:** 2026-12-13
- **Status:** done. On 2026-12-15, `--adapt-async 1 --adapt-swaps 96` went into the run config of
  [docs/RUN.md](../docs/RUN.md) (decision D-022, result 6).
- **Result:** `--adapt-async 1` (the asynchronous adaptive tier in the RAM copy mode) writes 7.0% faster on the warm
  server at 256K (95% range −0.2 to +14.1%, 3 + 3 sessions) and reads at the same speed. With `--adapt-swaps 96`, which
  keeps the start safe when the RAM copy fills the shared GPU memory, it wrote 7.5% faster (result 6). A token subset
  for the draft head (`--mtp-draft-vocab`) makes drafting 1.9 to 2.7 ms faster for each verify window: +10 to +13%
  write speed in clean one-shot runs, but only +1.8% on the warm server (within the noise), because the subset takes 40
  to 105 expert slots. A confidence limit for the draft length (`--spec-min-p 0.5`) and `--spec 4` are slower. With about 20.5 GiB
  of free RAM at the start, the run config cannot read a 4K prompt without free RAM falling below 1.5 GiB.
- **Question:** Which options of our engine make the run config faster without a loss of quality, with about 20 to 24
  GiB of free RAM at the start?
- **Hypothesis:** From the review of 2026-12-13 ([papers.md](papers.md), "Ideas for this laptop"): the draft head over
  all 248,320 tokens is a large part of the 4.5 ms draft time; the adaptive tier blocks each window for about 3 ms; a
  smaller RAM headroom and reads through the file cache help with less free RAM; a confidence limit makes the
  windows that fail shorter.

## Setup

- VagaStrata 2026.12.7 (the engine of 2026.12.6, `q4_lite`, CUDA 13.0, sm_120). RTX 5060 Laptop GPU 8 GB (driver
  616.56), Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS
  ([models.md](models.md)).
- The run config of docs/RUN.md at 256K: the KV cache in RAM (`--kv-resident 20480`), the draft layer of 2026-12-07
  with `--spec 3`, `--resident-experts`, `STRATA_ROW_PF=4096`.
- Three instruments:
  1. One-shot runs: `vaga/bench.py`, a 4,096-token prompt, 256 written tokens, greedy, `--pcie-frac 0`, `--stats`. The
     engine's run summary gives the parts of each verify window.
  2. Clean one-shot runs: as 1, with all experts in RAM (no `--resident-experts`, `--ram-keep-gib 1`,
     `STRATA_ARENA_PIN_GIB=12`, `STRATA_PIN_BY_NEED=1`) and 1,500 expert slots (`--expert-cache 1500`). No expert is
     read from the file, and each run has the same slots, so the draft options are the only difference.
  3. The warm server: `vaga/bench_warm.py`, 4,096-token prompts, 128 written tokens, sessions in the order A, B, B, A
     (A, B, B, A, A, B for the second test), 2 warm-up and 6 measured requests in each session. The run config as it is.
- Free RAM at the start: 21.4 to 24.2 GiB. For the runs with 20.5 GiB, a small program held
  3.3 GiB of RAM.
- Labels `exp22-*` in [`data/bench.jsonl`](data/bench.jsonl) and [`data/bench_warm.jsonl`](data/bench_warm.jsonl).

## Results [V]

**1. The run config with 21.4 GiB free** (`exp22-os-base`, instrument 1). The RAM copy is 11.89 GiB (16.14 GiB of
available RAM minus 4 GiB of headroom and 0.25 GiB), and 1.8 GiB of experts are only in the file. Of a window of
44.8 ms (2.38 tokens): the CPU pool call takes 21.2 ms (of it, the host reads experts from the file for 9.9 ms: 27 MB
for each window), the wait for the GPU 10.1 ms, the draft layer 4.4 ms, the adaptive tier 4.3 ms. Write 52.9 tok/s.
The lowest free RAM during the run was 1.6 GiB. With 23.4 to 23.8 GiB free at the start, the RAM copy was 12.83 GiB,
and the reads from the file took 1.5 to 2.0 ms of each window.

**2. With 20.5 GiB free** (`exp22-r20-*`). The test tool stopped each run, because free RAM fell below 1.5 GiB (to 0.8
to 1.4 GiB) while the prompt was read. The engine planned 5.7 GB of reads from the drive for the 4,096-token prompt
("file set 5.3 GiB does not fit the page cache 3.0 GiB"). The pages of the mapped model file stay in the engine's
working set until the prompt ends. A smaller RAM headroom (`STRATA_RESIDENT_HEADROOM_GIB=2`: a RAM copy of 12.84
instead of 10.83 GiB) and reads through the file cache (`STRATA_UNBUFFERED_LOAD=0`) did not prevent it.

In the direct read mode (the engine's choice in the runs `exp22-ctl-*`, with a RAM copy of 12 GiB), the lowest free
RAM was 5.5 to 5.7 GiB with 23.7 to 23.9 GiB at the start, against 2.2 to 2.7 GiB in the file-cache mode. But the reads
from the file took 17 to 21 ms of each window (1.2 to 1.5 GB/s), although the model file was not mapped.

**3. The draft options, clean one-shot runs** (instrument 2):

| Label | Option | Write (tok/s) | Window (ms) | Tokens for each window | Draft time (ms for each window) | Output |
|---|---|---:|---:|---:|---:|---|
| `exp22-ar-base` | none | 76.1, 75.0, 71.0 | 29.5, 29.2, 30.8 | 2.20 to 2.25 | 4.5 to 4.6 | `598373cba173` (runs 2 and 3) |
| `exp22-ar-dv` | `--mtp-draft-vocab draft_vocab.bin` (106,299 tokens) | 63.7*, 82.6 | 33.8*, 26.7 | 2.15, 2.22 | 2.7 | `debf1646bcd2` (run 2) |
| `exp22-ar-dven` | `--mtp-draft-vocab draft_vocab_en.bin` (40,525 tokens) | 73.9, 84.8 | 29.4, 26.0 | 2.18, 2.22 | 1.9 | `debf1646bcd2` (run 2) |
| `exp22-ar-s3minp` | `--spec-min-p 0.5` | 67.5, 69.8 | 23.0, 22.2 | 1.55 | 3.0 to 3.2 | `85486817e5c3` (both) |
| `exp22-ar-s4minp` | `--spec 4 --spec-min-p 0.5` | 73.2 | 24.1 | 1.77 | 3.6 | |
| `exp22-ar-s4` | `--spec 4` | 68.4, 73.4 | 37.8, 35.3 | 2.61 | 6.2 to 6.6 | `98893b68e735` (both) |

\*: in this run the reads of the n-gram table from the SSD were slow (0.97 s blocked in 256 tokens, against 0.31 to
0.37 s in the other runs).

- The subset head takes VRAM: 170.3 MiB for 106,299 tokens, 64.9 MiB for 40,525 tokens. With automatic slots, the
  run config had 1,508 or 1,573 instead of 1,613 expert slots.
- `--mtp-q4 head` (a 4-bit copy of the subset head) lowered the acceptance with the 106,299-token subset (0.631 against
  0.687, `exp22-os-dvq4`).
- The subset changes only the drafts: the main model verifies each token with its full head. The outputs of the runs
  with and without a subset agree for 60 of 256 tokens, then they take another continuation: a near-tie gives another
  top choice with another window composition, as with each change of the drafts
  ([LIMITATIONS.md](../docs/LIMITATIONS.md)).
- The first runs of instrument 2 (`1dcdca199ee8`, `7a3346e1a42f`, `a089912d8d07`) gave other outputs than their
  repeats: the measured CPU share of prompt reading can change the output of one-shot runs (LIMITATIONS.md).

**4. The warm server** (instrument 3, the run config as it is):

| A | B | Sessions | Write A, B (tok/s) | Read A, B (tok/s) | Change of B (95% range) | Drafts accepted |
|---|---|---|---|---|---|---|
| the run config (`exp22-warm-base`) | the subset `draft_vocab.bin` (`exp22-warm-dv`) | 2 + 2 | 62.5, 63.6 | 1,583, 1,557 | write +1.8% (−51.0 to +54.6), read −1.6% (−20.5 to +17.2) | 54%, 52% |
| the run config (`exp22-warm-base2`) | `--adapt-async 1` (`exp22-warm-async`) | 3 + 3 | 64.0, 68.5 | 1,575, 1,579 | write +7.0% (−0.2 to +14.1), read +0.3% (−3.0 to +3.5) | 52%, 54% |

- With `--adapt-async 1`, the engine log confirms the asynchronous tier ("`STRATA_ADAPT_FETCH` ... not used in this
  run (--adapt-async)"); the RAM copy mode does not use `STRATA_ADAPT_FETCH` in any case. Each of the three pairs of
  sessions wrote faster with it: +5.1%, +5.0% and +11.0%.

**5. The n-gram table.** In each run, the rows of the n-gram table came from the SSD: about 51,000 reads (212 MB) for
256 tokens, and the engine waited 0.31 to 0.37 s for them, about 10% of the decode time.

**6. The asynchronous tier with 96 swaps (2026-12-15).** With `--adapt-async 1` and the default 192 swaps (a cache
that holds 15.7% of the experts), the server did not start, two times of two: the verify buffers could not be
page-locked (`pinned-memory-exhausted`). The asynchronous tier reserves two exchange buffers for each swap (2 × 192,
about 0.6 GiB, page-locked). That day the RAM copy filled the shared GPU memory (12.82 GiB: 13.82 GiB left, minus the
1 GiB that the engine keeps for later buffers), and the extra 0.3 GiB took the rest. Without `--adapt-async 1`, the same
run config started. With `--adapt-swaps 96`, the tier reserves 2 × 96 buffers, as many as the blocking tier with 192
swaps: the server started, and `vaga/server_check.py` passed 5 of 5 checks.

The warm server (the run config; A without and B with `--adapt-async 1 --adapt-swaps 96`; 3 + 3 sessions in the order
A, B, B, A, A, B; labels `exp22-warm-base3` and `exp22-warm-async96`):

| Write A, B (tok/s) | Read A, B (tok/s) | Change of B (95% range) | Drafts accepted | Pairs of sessions |
|---|---|---|---|---|
| 62.7, 67.4 | 1,584, 1,595 | write +7.5% (−6.7 to +21.8), read +0.7% (−3.7 to +5.0) | 53%, 52% | −1.2%, +9.1%, +14.9% |

## Conclusion

- **`--adapt-async 1` is the best option found:** write +7.0% on the warm server at 256K, the same read speed and the
  same draft acceptance. It does not change the arithmetic. Only the time of the swaps into the expert cache changes,
  and the run config is not bit-exact from run to run already (the adaptive tier, decision D-015). With 192 swaps the
  start can fail (result 6): use `--adapt-swaps 96`, which wrote 7.5% faster.
- **The draft head subset** makes drafting 1.9 to 2.7 ms faster for each window, but it takes 65 to 170 MiB of VRAM
  (40 to 105 expert slots). On the warm server the net change was +1.8%, within the noise. The subset of 40,525 tokens
  holds English and code only: text in other scripts gets worse drafts, and only the speed changes. With fewer expert
  slots, a little more expert work runs on the CPU path, whose arithmetic is less precise (EXP-0012); this effect is far
  below what the yardstick resolves [E].
- **Keep `--spec 3` without a confidence limit.** `--spec-min-p 0.5` and `--spec 4` are slower here. The GPU work of a
  window is about 10 ms whatever its length, so long windows pay.
- **With about 20 GiB of free RAM, the engine is the limit, not an option.** Each long prompt makes free RAM fall below
  1.5 GiB, because the prompt reads gigabytes of experts through the mapped file. Then Windows must take RAM from other
  programs. The RAM options do not help. The fix is in the engine: read the prompt's experts from the file without the
  growth of the working set (bounded buffers with direct reads, or a release after each layer), and make the direct
  reads of the decode faster (a read of the next layer's experts ahead: arXiv 2612.15161 and 2612.13265 in
  [papers.md](papers.md)). This is the ROADMAP item "Less free RAM with the KV cache in RAM".

## Next steps

1. Done on 2026-12-15: `--adapt-async 1 --adapt-swaps 96` is in the run config of docs/RUN.md (decision D-022).
2. Optional: a draft head subset, chosen by the languages of use.
3. The engine work for about 20 GiB of free RAM (the conclusion above).

## Switches added

- None. The experiment used existing options and switches: `--adapt-async`, `--mtp-draft-vocab`, `--mtp-q4`,
  `--spec`, `--spec-min-p`, `--expert-cache`, `--ram-keep-gib`, `STRATA_RESIDENT_HEADROOM_GIB`,
  `STRATA_UNBUFFERED_LOAD`, `STRATA_ARENA_PIN_GIB`, `STRATA_PIN_BY_NEED`.
