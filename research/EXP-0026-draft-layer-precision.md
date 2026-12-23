# EXP-0026: The draft layer: expert precision and the cost-aware window

- **Date:** 2026-12-21
- **Status:** done. The run config of [docs/RUN.md](../docs/RUN.md) does not change.
- **Result:** A draft layer with IQ4_NL experts instead of Q2_0 experts accepted 0.674 instead of 0.627 of its drafts
  over five texts (difference +0.047, 95% range −0.014 to +0.108: not proved), and wrote 2.41 instead of 2.32 tokens for
  each verify window. It takes 216 MiB more VRAM, so the expert cache has 133 fewer slots, and the write speed does not
  change (−1.2%). The cost-aware draft window (`STRATA_SPEC_COST=1`) drafts fewer tokens in each window: more of them
  are accepted, but the windows do not write more tokens. In the run config, neither change writes faster: with about 22
  GiB of free RAM at the start, +0.3% and +1.9% (means); with 20.5 GiB, the IQ4_NL layer with `--spec 4` and the
  cost-aware window +1.6% (means of 7 + 7 runs, 95% range −6.6 to +9.8%; the medians −2.7%).
- **Question:** Do more precise experts in the draft layer (IQ4_NL instead of Q2_0) and the cost-aware draft window
  (`STRATA_SPEC_COST=1`) make the engine write faster on this laptop? The main model checks each draft token, so the
  output can change only at near-ties ([LIMITATIONS.md](../docs/LIMITATIONS.md), "MTP changes the text a little").
- **Hypothesis:** Our draft layer accepts 50 to 58% of its drafts ([EXP-0020](EXP-0020-draft-layer-1207.md), part 0).
  On an RTX 4070 Laptop 8 GB, the same draft layer with Q8_0 experts accepted 72.0% of its drafts, and with Q4_K
  experts 65.7%; with Q4_K experts, `--spec 4` and the cost-aware window it wrote 112.8 instead of 100.0 tok/s
  (Strata8GB, [upstream.md](upstream.md)) [C]. More precise draft experts raise the acceptance. They take about
  227 MB more VRAM, about 140 expert slots [E].

## Setup

- VagaStrata on the branch `review-1221` (`832bfc732`: the switches of EXP-0023 and EXP-0025 are removed, decision
  D-009). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power.
  Qwen4-35B-A3B UD-IQ4_XS ([models.md](models.md)).
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K.
- Two draft layers, made from shard 1, with the same dense part (67.7 MB):
  - `<pack>/mtp-rt-1207`, the draft layer of the run config: Q2_0 experts (226.5 MB), made with
    `terminal/tools/mtp_rt_q4.py` ([EXP-0020](EXP-0020-draft-layer-1207.md)).
  - `<pack>/mtp-rt-1207-iq4nl`: IQ4_NL experts (453.0 MB), made with
    `terminal/tools/qwen4_mtp_rt.py --experts iq4_nl` in 2.7 minutes. The engine reads the format from its
    `experts.txt`.
- Setups: `q2-s3` (the run config: Q2_0, `--spec 3`), `q2-s3-cost` (with `STRATA_SPEC_COST=1`), `q2-s4-cost` (and
  `--spec 4`), `nl-s3` (IQ4_NL, `--spec 3`), `nl-s3-cost` and `nl-s4-cost`.
- `vaga/bench.py`, one-shot, 256 written tokens, greedy. The prompts are the start of `vaga/bench/prompt.txt` (prose):
  4,096 tokens, and for the fixed runs also 512, 1,024, 2,048 and 3,072 tokens. Fixed runs: `--pcie-frac 0` and
  `--adapt-async 0`, so that each setup gives the same output each time (EXP-0025). The draft statistics come from the
  engine's summary (drafts accepted, tokens for each window, drafts accepted in each window).
- Free RAM at the start: 21.7 to 22.9 GiB, or 20.5 to 21.0 GiB. For the start with about 20.5 GiB, a small program held
  the difference.
- Labels `r5-1221-*` and `exp26-*` in [`data/bench.jsonl`](data/bench.jsonl).

## Results [V]

**0. The build of this experiment (AGENTS.md rule 5).** A: the build of `973979167` (the daily build before it). B: the
same code without the three switches. The run config as it is, 21.7 to 22.6 GiB of free RAM at the start, the order A,
B, B, A, A, B:

| | Write (tok/s) | Read (tok/s) | Drafts accepted | Tokens for each verify window | Lowest free RAM (GiB) |
|---|---|---|---|---|---|
| A (`973979167`) | 52.4, 56.0, 52.1 | 926, 1,033, 1,341 | 0.50, 0.58, 0.58 | 2.00, 2.16, 2.16 | 2.2 to 2.7 |
| B (`832bfc732`) | 59.5, 58.2, 58.7 | 1,335, 1,108, 1,239 | 0.53, 0.58, 0.58 | 2.06, 2.16, 2.16 | 2.6 to 2.8 |
| Change of the medians | +12.0% | +19.9% | | | |
| Change of the means (95% range) | +9.9% (+0.5 to +19.3%) | +11.6% (−28.9 to +52.0%) | | | |

- B is not slower. The change cannot make the engine faster: the removed switches were read one time at the start or
  one time for each prompt. Thus the +9.9% shows the spread of one-shot runs [E].
- Four of the six runs, two of A and two of B, gave the same output (`3cffb54ce0f0`, as in the rule 5 runs of
  [EXP-0024](EXP-0024-lookahead-start.md) and [EXP-0025](EXP-0025-read-ahead.md)). The first run of each build gave
  another output: the adaptive parts of the run config ([LIMITATIONS.md](../docs/LIMITATIONS.md)).

**1. The draft layers in VRAM.** The Q2_0 layer takes 325 MiB of VRAM (experts 216, dense 64), and the expert cache
has 1,613 slots. The IQ4_NL layer takes 541 MiB (experts 432, dense 61), and the expert cache has 1,480 slots (133
fewer). Drafting takes 4.5 to 4.7 ms for each window with `--spec 3` for both layers, and 5.0 ms with the IQ4_NL layer
and `--spec 4`.

**2. Fixed runs, five texts** (the prompts of 512 to 4,096 tokens; one run for each prompt and setup; about 22 GiB
free). The speed ratio is the geometric mean of the five ratios against `q2-s3`:

| Setup | Drafts accepted (mean) | Tokens for each window (mean) | Write (tok/s, mean) | Speed ratio | Ratios for each text |
|---|---|---|---|---|---|
| `q2-s3` (the run config) | 0.627 | 2.32 | 69.1 | 1.000 | |
| `nl-s3` | 0.674 | 2.41 | 68.0 | 0.988 | 0.94 to 1.04 |
| `q2-s4-cost` | 0.689 | 2.18 | 68.8 | 0.992 | 0.84 to 1.07 |
| `nl-s4-cost` | 0.738 | 2.51 | 68.1 | 0.988 | 0.85 to 1.12 |

- With `--spec 3`, the IQ4_NL layer accepted more drafts with each of the five texts; with `--spec 4` and the cost-aware
  window, with four of the five. Each setup writes its own text (result 3), so this is probable, not proved. The tokens
  for each window rise by 4% (`--spec 3`) and 8% (`--spec 4` with the cost-aware window), but the windows take longer:
  fewer expert slots, larger windows.
- With the 4,096-token prompt only: `q2-s3-cost` 63.5 tok/s (0.652, 1.90 tokens for each window) and `nl-s3-cost`
  61.1 tok/s (0.595, 2.05), against 63.1 tok/s for `q2-s3`.

**3. The output.** The fixed run of `q2-s3` with the 4,096-token prompt gave `8a02e36f018b`, the output of the fixed
runs of EXP-0023 to EXP-0025: the build without the switches gives the same output. Each other setup gives another
text from token 17 on: a near-tie there falls the other way when the windows differ. Thus each setup writes its own
text, and the acceptance of one run depends on that text (0.52 to 0.91 over the five prompts). Compare draft setups
over several texts.

**4. The run config, about 22 GiB free** (22.6 to 22.9 GiB at the start; the order A, B, C, C, B, A, A, B, C):

| Setup | Write (tok/s) | Read (tok/s) | Drafts accepted (mean) | Tokens for each window (mean) |
|---|---|---|---|---|
| `q2-s3` (A) | 57.9, 54.6, 55.3 | 1,245, 1,229, 1,435 | 0.582 | 2.16 |
| `q2-s3-cost` (B) | 54.8, 54.6, 58.9 | 1,217, 1,105, 1,425 | 0.668 | 1.76 |
| `nl-s4-cost` (C) | 55.4, 59.7, 55.9 | 1,168, 1,133, 1,003 | 0.663 | 1.94 |

- The change of the means (95% range). B against A: write +0.3% (−8.5 to +9.2%), read −4.2%. C against A: write +1.9%
  (−6.7 to +10.6%), read −15.5% (−33.8 to +2.8%). One more run of `nl-s3` (label `exp26-nl-s3`): write 54.7 tok/s.

**5. The run config, 20.5 GiB free** (20.5 to 21.0 GiB at the start, the lowest free RAM 1.9 to 2.9 GiB; A and C in
the order A, B, C, C, B, A, A, B, C, then A, C, C, A, A, C, C, A):

| Setup | Write (tok/s) | Read (tok/s) | Drafts accepted (mean) | Tokens for each window (mean) |
|---|---|---|---|---|
| `q2-s3` (A) | 56.1, 47.3, 45.3, 48.5, 52.4, 53.9, 54.6 | 635, 661, 730, 654, 737, 886, 851 | 0.615 | 2.25 |
| `q2-s3-cost` (B) | 51.5, 56.6, 45.1 | 789, 817, 672 | 0.763 | 1.90 |
| `nl-s4-cost` (C) | 54.0, 51.4, 57.4, 50.4, 51.0, 48.7, 50.9 | 707, 760, 640, 786, 651, 687, 637 | 0.747 | 2.27 |

- The change of the means (95% range). C against A (7 + 7 runs): write +1.6% (−6.6 to +9.8%), read −5.6% (−18.8 to
  +7.6%); the median of the write speed −2.7%. B against A (7 + 3 runs): write −0.2% (−23.6 to +23.3%). After the first
  three runs of each, C seemed 14% faster: the spread of the texts.

## Conclusion

- More precise draft experts probably raise the acceptance, but on this laptop the VRAM is worth more as expert
  slots: the IQ4_NL layer does not write faster.
- The cost-aware window keeps the windows short when the drafts cost much: a higher acceptance, the same or fewer
  tokens for each window, no gain.
- The run config keeps the draft layer with Q2_0 experts, `--spec 3` and no cost-aware window.
- The result of Strata8GB does not transfer [E]: it ran on Linux with all experts in RAM, compared Q8_0 with Q4_K
  experts in the draft layer, and used other texts.
- Two draft setups write different texts after an early near-tie. Measure the acceptance of a draft change over
  several prompts.
- An instrument for the next comparison (found after these runs, not used here): with `STRATA_FOLLOW=<file>`, the engine
  decodes given token ids instead of its own choices, and it accepts a draft exactly when it matches them. Thus each
  draft setup drafts for the same text. `terminal/tools/force_check.py` drives it through the engine's serve loop.

## Switches added

None.
