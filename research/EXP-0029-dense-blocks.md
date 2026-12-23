# EXP-0029: The dense matrices in a few blocks of VRAM

- **Date:** 2026-12-21 and 2026-12-22
- **Status:** done
- **Result:** The driver's rounding took 550 MiB of VRAM. With blocks of 32 MiB, 34 MiB are lost. The expert cache at
  256K holds 1,933 instead of 1,608 experts, and the warm server wrote 71.4 instead of 62.8 tok/s with 20.5 GiB of free
  RAM at the start (2 + 2 sessions, no proof of the exact size).
- **Question:** How much VRAM do the dense matrices lose to the driver's allocation size, and how many more expert slots
  does the engine get when many matrices share one allocation?
- **Hypothesis:** The driver gives each `cudaMalloc` whole pages of 2 MiB. Many matrices of Qwen4-35B-A3B are a little
  larger than one page (160 of 2.125 MiB, 140 of 1.06 MiB), so about half of their last page is lost. Upstream #9395
  reports 548 MiB less VRAM with one block (Linux) [C].

## The change

- `NativeDense` places its matrices in blocks of 32 MiB: each matrix goes to the first block with room, on a multiple of
  256 bytes. Before, each matrix had a `cudaMalloc` of its own. The bytes of the matrices and the kernels do not change.
- This is not the port of upstream `1d087756e` (`STRATA_NATIVE_DENSE_ARENA`, opt-in, 273 more lines). That version adds
  a second pass over the model file that must find the same matrices as the load. The blocks need no second pass, and
  the loader has 38 lines less than before.

The loss for UD-IQ4_XS, from the sizes in the model file (1,502 MiB of matrices with the hyper-connection copies):

| Allocation | VRAM | Lost | More expert slots |
|---|---:|---:|---:|
| One for each matrix (before) | 2,052 MiB | 550 MiB | |
| Blocks of 16 MiB | 1,668 MiB | 166 MiB | 236 |
| Blocks of 32 MiB (chosen) | 1,536 MiB | 34 MiB | 318 |
| Blocks of 64 MiB | 1,536 MiB | 34 MiB | 318 |

## Setup

- RTX 5060 Laptop GPU 8 GB (sm_120), Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B
  UD-IQ4_XS ([models.md](models.md)). The run config of [docs/RUN.md](../docs/RUN.md) at 256K.
- A: the build of [EXP-0028](EXP-0028-ram-copy-follows-the-use.md). B: A with the blocks.
- `vaga/bench_warm.py --mixed --free-start-gib 20.5`: sessions A, B, B, A; 6 requests in each, a 4,096-token prompt of
  another kind each time, 256 written tokens.

## Results [V]

| | A: one allocation for each matrix | B: blocks |
|---|---:|---:|
| Expert slots at 256K | 1,608 | 1,933 |
| Write speed of the sessions (tok/s) | 59.0, 66.6 | 74.8, 68.0 |
| Read speed of the sessions (tok/s) | 1,692, 1,879 | 2,283, 2,131 |
| Lowest free RAM (GiB) | 1.7, 1.5 | 2.5, 2.1 |

- The second A session stopped after 5 requests, because the free RAM fell to 1.5 GiB. The release of the pages that the
  CPU pool reads (EXP-0028) came after this comparison.
- The comparison of the daily build with all changes is in [EXP-0030](EXP-0030-dflash2.md).
- The matrices have the same bytes at other addresses. The GPU tests of the dense matrices pass
  (`native_dense_price_test`, `native_dense_ple_key_test`, `native_dense_hc_default_test`). Their test file had the 48
  layers of another model, so they could not run on the `q4_lite` build before; it is repaired.

## The VRAM at 256K after this change

The free VRAM at each step of a start (`STRATA_TRACE=1`), with the sizes from the code:

| Step | Free after it (MiB) | Taken (MiB) |
|---|---:|---:|
| The CUDA context, the program and the pack's own weights (132 MiB) | 6,833 | |
| The dense matrices (1,498 MiB, in 1,536 MiB of blocks) and the session: 20,480 KV cells for each QSA layer, the QSA index, the running states | 4,629 | 2,204 |
| The draft head (398 MiB) and the draft layer (326 MiB) | 3,901 | 728 |
| The buffers of the draft layer | 3,681 | 220 |
| The expert cache: 1,935 slots | 499 | 3,182 |
| The prompt path, the verify windows and their graphs | 391 | 108 |

- The index of the QSA layers is the next large part: one key of 128 values for each 4 cells, as 32-bit floats, for the
  whole context (32 MiB for each QSA layer at 256K). A short conversation uses a small part of it. See docs/ROADMAP.md.

## Conclusion

Keep the blocks. The output changes only as with a larger expert cache: more experts run on the GPU. The engine
estimates 192 MiB for what comes after the expert cache, and 101 MiB are used here, so about 90 MiB more than the
reserve stay free. That is a safety margin for other settings; we leave it.

## Switches added

None.
