# EXP-0030: The DFlash2 drafter

- **Date:** 2026-12-22
- **Status:** done. The drafter is in the run config of [docs/RUN.md](../docs/RUN.md) (decision D-026)
- **Result:** Yes, a little. On the same words it wrote 6% faster than the draft layer with 20.5 GiB of free RAM at the
  start (95% range over five texts −4 to +17%) and 9% faster with 24 GiB (six texts). Code and JSON gain most (up to
  +22%), one text about documents lost 5 to 7%. It needs a stricter threshold than upstream's default, and our version
  takes 200 MiB less VRAM. All changes of these days together write 24% faster and read 2.6 times as fast as the daily
  build of 2026-12-21.
- **Question:** Does upstream's DFlash2 drafter write faster on this laptop than the draft layer of the model file?
- **Hypothesis:** The draft layer proposes one token after the other. DFlash2 proposes a block of 7 tokens in one pass,
  from the states of the main model. Upstream uses it for this model by default since v0.2.37.

## What was ported

- Upstream `61c21fece` by ferstar, with work of Noir-Lime and li-yifei (pull requests #7797, #7810 and #7949): the Qwen4
  shape of the drafter, its attention kernels and its pack tool. Left out: the SYCL file and the launcher parts.
- The drafter is [RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)
  ([models.md](models.md)). `terminal/tools/dflash2_pack.py` makes a pack of 223 MB from it (Q4_0 weights and Q4_0
  selector tables).

## Our changes: less VRAM

Each 1.6 MiB of VRAM is one more expert slot. Upstream's version took 242 MiB for the drafter and 112 MiB for the states
of the prompt ("taps").

| Change | VRAM |
|---|---:|
| The selector's two tables (68 MiB) stay in page-locked RAM. A draft reads 119 rows of them: 17 KB | −68 MiB |
| One allocation for all key and value rings (the driver gives whole 2 MiB pages) | −18 MiB |
| The taps of a prompt are a part of the VRAM that the prompt borrows from the expert cache | −112 MiB |

With these changes the engine has 2,003 expert slots with DFlash2 and 1,935 with the draft layer.

## The threshold

`--draft-conf` is the lowest product of the drafter's probabilities for a token to go into the window. Upstream's
default for Qwen4 is 0.35. Here a window costs about 14 ms and 4.2 ms for each token in it, because the CPU computes
experts too. The product is too optimistic: of the tokens that it rates 0.35 to 0.5, the model accepts about 30%.

The warm server wrote the same six texts in each session (4,096-token prompts, 384 tokens each, `STRATA_FOLLOW_DIR`),
with about 24 GiB of free RAM at the start:

| Drafter | Threshold | Tokens for each window | Window size | Accepted | Window (ms) | Write (tok/s) |
|---|---:|---:|---:|---:|---:|---:|
| Draft layer, `--spec 3` | | 2.39 | 3.1 | 0.66 | 28.3 | 85 |
| DFlash2, upstream's version | 0.20 | 2.81 | 4.4 | 0.53 | 33.1 | 85 |
| DFlash2, upstream's version | 0.35 | 2.65 | 3.6 | 0.63 | 31.2 | 85 |
| DFlash2, upstream's version | 0.50 | 2.46 | 3.0 | 0.75 | 26.5 | 93 |
| DFlash2, tables in RAM | 0.50 | 2.48 | 3.0 | 0.75 | 27.0 | 92 |
| DFlash2, tables in RAM | 0.60 | 2.32 | 2.6 | 0.81 | 26.2 | 88 |
| Draft layer, `--spec 3` (later) | | 2.38 | 3.1 | 0.66 | 27.9 | 85 |
| DFlash2, all changes | 0.50 | 2.45 | 3.0 | 0.73 | 27.5 | 89 |
| DFlash2, all changes | 0.70 | 2.15 | 2.4 | 0.85 | 23.3 | 92 |
| DFlash2, all changes | 0.80 | 1.98 | 2.1 | 0.89 | 22.3 | 89 |

- Two sessions of one setup differ by up to 5%. Thresholds of 0.5 to 0.8 are equal within that.
- Selector tables in BF16 (upstream's choice for cards of 16 GB and more) gave the same speed as Q4_0.

## Comparison

`vaga/bench_warm.py --mixed --free-start-gib 20.5`: a 4,096-token prompt of another kind in each request, 256 written
tokens, one warm-up and five measured requests in each session, the order A, B, B, A for each pair. All sessions wrote
the words that the daily build wrote in a session before (`STRATA_FOLLOW_DIR`).

| Build | Sessions | Write (tok/s) | Read (tok/s) | Drafts accepted | Lowest free RAM (GiB) |
|---|---:|---:|---:|---:|---:|
| The daily build of 2026-12-21, draft layer | 2 | 64.9 (68.0, 61.8) | 833 (903, 763) | 74% | 1.5 to 1.7 |
| The new build, draft layer | 4 | 75.5 (73.6 to 76.5) | 2,159 (2,012 to 2,221) | 75% | 3.1 to 3.2 |
| The new build, DFlash2 with `--draft-conf 0.7` | 2 | 80.3 (83.0, 77.6) | 2,165 (2,214, 2,115) | 86% | 3.0 to 3.1 |

The same numbers text by text (the write speed; the range is that of the five texts):

| Change | C++ | Documents | Python | JSON | CUDA | Mean (95% range) |
|---|---:|---:|---:|---:|---:|---|
| New build against the daily build | +21% | +21% | +6% | +12% | +22% | +16.4% (+8.0 to +25.4%) |
| DFlash2 against the draft layer | +3% | −7% | +13% | +13% | +10% | +6.1% (−4.2 to +17.4%) |
| Both | +25% | +12% | +20% | +27% | +34% | +23.5% (+13.9 to +33.8%) |

For each request, the daily build read about 8,700 experts from the model file, the new build about 1,000, and with
DFlash2 about 800. The read speed of the new build is 2.6 times that of the daily build (95% range 2.4 to 2.9): the
refill of the borrowed slots reads the RAM copy and not the model file
([EXP-0028](EXP-0028-ram-copy-follows-the-use.md)). Less file work also leaves the GPU less idle: its mean clock was
2,570 to 2,640 instead of 1,780 to 1,800 MHz.

## Quality: does the drafter change the answers? [V]

By design it cannot choose a token: a draft counts only if it is the token that the main model picks for that place, for
greedy and for sampled answers. The windows have other sizes, so the rounding of the main model's numbers can differ.
This was measured.

- Eight passages of text that no setup wrote (prose, C++, CUDA, Python, documents, JSON): 1,500 tokens as the prompt,
  the next 500 tokens forced as the answer (`STRATA_FOLLOW_DIR`). For each token, the engine logged the main model's
  probabilities (`STRATA_FOLLOW_LOGPOS`, `STRATA_LOGPOS_TOPK=20`): 4,000 tokens in each session.
- The run config of docs/RUN.md in three setups, two sessions each, in the order 1, 2, 3, 3, 2, 1.

| Setup | Perplexity of the text | The text's token is the first choice |
|---|---:|---:|
| 1: no drafter | 3.765, 3.780 | 70.4%, 70.2% |
| 2: the draft layer | 3.784, 3.774 | 70.2%, 70.1% |
| 3: DFlash2, `--draft-conf 0.7` | 3.783, 3.755 | 70.2%, 70.3% |

| Pair of sessions | Mean KL | Another first choice |
|---|---:|---:|
| The same setup twice (3 pairs) | 0.013 to 0.015 | 4.5 to 4.8% |
| No drafter and DFlash2 (4 pairs) | 0.014 to 0.016 | 4.5 to 5.3% |
| The draft layer and DFlash2 (4 pairs) | 0.013 to 0.014 | 4.6 to 4.8% |

Two setups differ no more than two sessions of one setup. The rest comes from the adaptive tier, which moves experts
between the CPU and the GPU (decision D-015). DFlash2 has no loss of quality.

## Checks

- `dflash2_q4lite_test` on the GPU: the attention kernels against their CPU reference, with and without the tensor-core
  path.
- `dflash2_ring_test` on the GPU: a rebuilt row of the key and value rings equals the original bit for bit with
  `STRATA_DF2_CTX_BATCH=0`. With the batched path of the prompt rows (the default, as upstream) the rows differ by
  rounding, so the test's comparison fails there; the main model checks every draft.
- Prompts of 16,900 tokens (three chunks) and a short second turn after each: the same number of tokens for each window
  as with the separate buffer for the taps (2.59 and 2.59, 1.65 and 1.65).
- A review found that a refused drafter kept its VRAM, that `--no-prefill-borrow` had no price for the taps, and that
  the server rule applied to other models too. These points are fixed. 457 server tests of the drafter choice pass.

## Conclusion

- With 8 GB of VRAM, a drafter is worth its VRAM only when the gain is larger than that of the expert slots it takes.
  DFlash2 with our changes takes less VRAM than the draft layer and gives more tokens for each window at the same window
  size.
- Use `--draft-conf 0.7`. The best value depends on the cost of a token in a window, thus on the share of the experts
  that the CPU computes.

## Switches added

None.
