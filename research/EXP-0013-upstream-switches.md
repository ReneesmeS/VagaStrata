# EXP-0013: Three upstream switches in the daily setup

- **Date:** 2026-12-05
- **Status:** done
- **Question:** Do upstream switches that our build already has make the daily setup faster, without a change of
  the output?
- **Result:** `STRATA_DF_PLE=1` (#8017) with `STRATA_GRAPH_PRIO=1` and `STRATA_LFUSE_PAIR=0` (#7916) are bit-exact and
  not slower: write +2.5%, read +5.2% (medians, within the noise). `STRATA_ADAPT_OVERLAP_RESIDENT=1` gave no clear
  result (write +2.0%, read +0.3%).

## Setup

- VagaStrata 2026.12.2 (`q4_lite`). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600,
  Windows 11. Qwen4-35B-A3B UD-IQ4_XS.
- The daily 256K run config (int8 KV cache, the draft layer on, the RAM copy page-locked). B adds the switches with
  `--env`; the run config itself does not change.
- The switches:
  - `STRATA_DF_PLE=1`: the n-gram table's post-operations fused in the verify windows. Upstream #8017 makes it the
    default on sm_120 with CUDA 13.
  - `STRATA_GRAPH_PRIO=1`, `STRATA_LFUSE_PAIR=0`: the defaults that upstream #7916 sets for `q4_lite` on sm_120.
  - `STRATA_ADAPT_OVERLAP_RESIDENT=1`: the adaptive tier's copies overlap the verify windows in the resident RAM
    mode. Upstream measured +7.0% on an RTX A4000 and −2.6% on an RTX 3060 [C].

## Method

- Output: the yardstick of [EXP-0012](EXP-0012-precision-of-the-paths.md) with the first three switches.
- Speed: `vaga/bench_ab.py`, order A, B, B, A, A, B, a 4,096-token prompt and 128 tokens, each run from 55 C or
  cooler. Raw data: [`data/bench.jsonl`](data/bench.jsonl), labels `exp13-*`.
- Server: `vaga/server_check.py --needle-tokens 32000` with the daily config and the first three switches.

## Results [V]

**Output.** With `STRATA_DF_PLE=1`, `STRATA_GRAPH_PRIO=1` and `STRATA_LFUSE_PAIR=0`, the yardstick result file was
byte-identical to the reference (EXP-0012). `STRATA_ADAPT_OVERLAP_RESIDENT` acts only with the adaptive tier, which
does not repeat its answers (decision D-015), so it cannot be checked bit for bit.

**Speed, #8017 and #7916 switches** (A: the daily config; B: with the three switches):

| Run | 1 A | 2 B | 3 B | 4 A | 5 A | 6 B |
|---|---:|---:|---:|---:|---:|---:|
| Write (tok/s) | 45.0 | 44.7 | 45.5 | 42.1 | 44.4 | 46.4 |
| Read (tok/s) | 726 | 764 | 747 | 710 | 757 | 788 |
| Drafts accepted | 61% | 65% | 60% | 69% | 71% | 64% |

Medians: write 44.4 against 45.5 tok/s (+2.5%), read 726 against 764 tok/s (+5.2%). The ranges overlap.

**Speed, `STRATA_ADAPT_OVERLAP_RESIDENT=1`** (A: the daily config; B: with the switch):

| Run | 1 A | 2 B | 3 B | 4 A | 5 A | 6 B |
|---|---:|---:|---:|---:|---:|---:|
| Write (tok/s) | 45.8 | 47.8 | 46.4 | 41.8 | 45.5 | 44.3 |
| Read (tok/s) | 784 | 786 | 792 | 808 | 729 | 740 |
| Drafts accepted | 62% | 70% | 60% | 54% | 58% | 61% |

Medians: write 45.5 against 46.4 tok/s (+2.0%), read 784 against 786 tok/s (+0.3%). The ranges overlap.

**Server check** with the first three switches: 7 of 7 checks passed. Long prompt: 31,263 tokens at 1,131 tok/s
(1,127 tok/s without the switches, [EXP-0011](EXP-0011-commit-double-charge.md)); next turn: 1.0 s. The 128K run
config also started and answered with the three switches (`vaga/repeat_check.py`, label
`exp13-128k-switches-start`).

## Conclusion

- The daily runs alone varied from 41.8 to 45.8 tok/s, mostly with the share of accepted drafts (54 to 71%). Three
  runs for each case cannot show a change of 2%.
- `STRATA_DF_PLE=1`, `STRATA_GRAPH_PRIO=1` and `STRATA_LFUSE_PAIR=0`: bit-exact, not slower, both medians higher.
  Use them in the daily run config. Upstream makes them defaults for this GPU type.
- `STRATA_ADAPT_OVERLAP_RESIDENT=1`: no clear result. Do not use it now.
- `vaga/bench_ab.py` printed no table for these runs: its default pairing needed the same options. It now pairs by
  prompt length when A and B differ in more than their labels.

## Next step

- Done on 2026-12-05: both run configs of the daily setup (256K and 128K) have the three switches in their `env`.
- A benchmark of a warm server (the one-shot runs of `bench.py` start cold) with more runs, for changes of 2 to 5%.

## Switches added

- None. The switches are upstream's.
