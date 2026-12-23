# EXP-0031: Upstream 0.2.37 against our engine, and its CPU pool

- **Date:** 2026-12-22
- **Status:** done
- **Result:** No, it is as fast as ours: with the draft layer it writes 97 against 92 tok/s, with DFlash2 95 against 96
  tok/s (the noise is about 5%). But its CPU pool needed 19% less time for the same experts. Five of its parts keep the
  output bits and are ported: our pool needs 9% less time, a window 3%. The rest of the difference is the memory of the
  RAM copy: ordinary memory with all experts against our page-locked copy.
- **Question:** Is upstream's engine 0.1.89 (v0.2.37) faster than ours on this laptop? If yes: which part of a window is
  faster, and can we take it over with the same output bits?
- **Hypothesis:** Upstream reports large gains on other cards, and another user reports 94 to 122 tok/s on our GPU [C]
  (#8953). v0.2.37 turns 22 speed switches on for small RTX 50 cards.

## Setup

- RTX 5060 Laptop GPU 8 GB (sm_120, 26 SMs), Intel Core Ultra 7 251HX (6 P-cores in the pool), 32 GB DDR5-5600, Windows
  11, AC power.
- Upstream: its release package for Windows and CUDA 13 (engine 0.1.89, SHA-256 of the archive
  `2999584688b54ecb7e81c8f01ee14d7dff57bb29b8242387721cb6ae6c0976cf`). It reads our pack, the GGUF files and our draft
  layer as they are.
- Both engines: Qwen4-35B-A3B UD-IQ4_XS ([models.md](models.md)), the run config of [docs/RUN.md](../docs/RUN.md) at
  256K, about 24.5 GiB of free RAM at the start, a warm server.
- Six texts (prose, C++, documents, Python, JSON, CUDA) of 4,096 tokens, 384 written tokens each. All sessions wrote the
  same words (`STRATA_FOLLOW_DIR`), so the engines verify the same tokens.

## The two engines [V]

| Engine | Drafter | Write (tok/s) | Read (tok/s) | Window (ms) | VRAM hits | Expert slots | Lowest free RAM (GiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| Ours ([EXP-0030](EXP-0030-dflash2.md)) | draft layer | 92.2 | 2,343 | 26.4 | 74% | 1,935 | 5.0 |
| Upstream 0.2.37 | draft layer | 96.9 | 2,462 | 25.0 | 64% | 1,586 | 3.5 |
| Ours | DFlash2, `--draft-conf 0.7` | 95.6 | 2,326 | 24.0 | 73% | 2,003 | 5.3 |
| Upstream 0.2.37 | DFlash2, `--draft-conf 0.7` | 95.0 | 2,381 | 23.6 | 63% | 1,541 | 3.4 |
| Upstream 0.2.37, switches off (`STRATA_SM120_PERF=0`) | draft layer | 95.4 | 1,923 | 25.4 | 64% | 1,586 | 3.7 |

- One session for each line; two sessions of one setup differ by up to 5%.
- Upstream needs less time for a window although fewer experts hit its VRAM. Its 22 switches change the read speed
  (+28%), not the write speed.
- Upstream's RAM copy holds all other experts (15.2 to 15.8 GiB, locked in the working set, not page-locked) and leaves
  less free RAM.
- The PCIe share does not explain it: our engine without it (`--pcie-frac 0`) needs 26.0 instead of 26.1 ms.

## Where a window's time goes [V]

`STRATA_DECODE_TIMING=1`, the draft layer, `--pcie-frac 0`, and the same number of expert slots (1,586), in ms for each
window:

| Part | Ours | Upstream |
|---|---:|---:|
| The CPU pool computes the missed experts (7.1 in each layer) | 12.40 | 10.04 |
| The host waits for the GPU | 9.24 | 8.92 |
| The host prepares the pool's jobs | 0.36 | 0.03 |
| Draft | 3.56 | 3.44 |
| The wait for the adaptive tier | 0.32 | 0.78 |
| The window | 27.78 | 25.04 |

The CPU pool is the difference: 19% less time for the same experts.

## The port

These parts of upstream's `642d27b6a` keep the output bits and are used for our formats (IQ4_XS gate and up rows, Q4_K
down rows):

- The thread that ends the last gate/up task of an expert quantizes its hidden rows at once. Before, the first down task
  did it, and the others waited.
- The tasks begin on a multiple of 4 rows, for the kernels that compute 4 rows at a time.
- The 4-row loops request the rows 4 KiB ahead, as the one-row loops do (`STRATA_ROW_PF`).
- The activation quantizer keeps four running maxima and takes its block sums from the packed bytes.
- Two integer accumulators for two tokens in the shared IQ rows.

Not taken: the rows for other formats, the queues for two CCDs, the governor, the lazy start of the pool.

The same setup as above (1,586 slots, `--pcie-frac 0`), sessions A, B, B, A, in ms for each window:

| Part | A: before | B: with the port | By text |
|---|---:|---:|---|
| The CPU pool | 12.73 | 11.58 | −0.7 to −1.5 |
| The host prepares the jobs | 0.40 | 0.55 | |
| The window | 28.09 | 27.18 | −0.5 to −1.5 |

Fixed one-shot runs (`--pcie-frac 0 --adapt-async 0`, 4,096-token prompt, 256 written tokens) give the same text before
and after the port (output hash `4f42866d648f`). The CPU tests pass: 187 passed, 10 skipped, none failed.

With the run config and about 24.4 GiB of free RAM (`vaga/bench_warm.py --mixed`, sessions A, B, B, A, the same words):
write 98.4 to 99.9 tok/s (+1.6%, 95% range over five texts −2.8 to +6.2%), read 2,407 and 2,400 tok/s. The gain of a
window is smaller than the noise of the write speed.

## The rest of the difference: the memory [V]

One session for each line, the new pool, 1,586 slots:

| RAM copy | Context | Experts read from the file in a window | CPU pool and jobs (ms) | Window (ms) | Read (tok/s) | Lowest free RAM (GiB) |
|---|---|---:|---:|---:|---:|---:|
| Page-locked, 12.87 GiB (the run config) | 256K | 4.4 | 12.1 | 27.2 | 2,255 | 5.0 |
| Page-locked, 14.29 GiB | 128K | 0.9 | 11.1 | 26.8 | 2,321 | 5.0 |
| Ordinary memory, 14.87 GiB (`STRATA_RESIDENT_PIN=0`) | 256K | 2.9 | 10.2 | 25.8 | 1,956 | 3.2 |
| Ordinary memory, 15.98 GiB | 128K | 0.0 | 10.2 | 25.3 | 2,127 | 3.6 |

- With all experts in ordinary memory, our pool needs the time of upstream's (10.1 ms).
- An expert that the pool reads from the mapped file costs about 0.2 ms more than one from the RAM copy: its 416 pages
  of 4 KiB each cause a page fault.
- Page-locked memory costs about 0.6 ms for each window. The cause is not known. A copy of ordinary memory that is
  registered with the driver afterwards is not faster (12.6 ms).
- We keep the page-locked copy: the prompt's loan, the refill and the follower of
  [EXP-0028](EXP-0028-ram-copy-follows-the-use.md) need it. Without it, the read speed falls by 13%, the first token
  comes 0.3 s later, and 1.8 GiB less RAM stay free.

## Conclusion

- Keep the port. Our engine is at the level of upstream 0.2.37 on this laptop, with 1.5 to 2 GiB more free RAM.
- Upstream does not name the authors of these parts: `642d27b6a` holds 340 pull requests in one commit.
- The next gain in the CPU path is the RAM copy: fewer reads from the mapped file, and the reason for the 0.6 ms of the
  page-locked memory.

## Switches added

None.
