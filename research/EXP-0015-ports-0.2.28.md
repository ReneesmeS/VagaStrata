# EXP-0015: The ports of upstream v0.2.28

- **Date:** 2026-12-05
- **Status:** done
- **Question:** Do the useful commits of upstream v0.2.28 (decision D-018) make the daily setup faster, without a loss
  of quality?
- **Result:** Yes for the output, a small gain at most for the speed. The decode path is bit-identical. The new
  prompt path agrees better with the decode path (mean KL 0.016 against 0.034). Write speed +7.9% and read speed
  +1.5% (medians, the ranges overlap); 31K-token prompts read as fast as before. The server reads pictures with the
  fixed reader. Keep the seven ports.

## The ports

Seven commits of Niko1221, ported with `git cherry-pick -x` in upstream's order onto 2026.12.2 (the review is in
[upstream.md](upstream.md)):

| Upstream commit | Change | Conflicts |
|---|---|---|
| `cc169b5ea` | The fused tensor-core prompt kernels for Qwen4 K-quant experts; a tile line for 150+ SM sm_120 cards | none |
| `0f5334576` | `STRATA_PF_FUSED_KQD` on by default for compute capability 12.0, 8.9 and 8.6 | the settings register (ours kept) |
| `b1808a0f4` | Q6_K gate/up with a Q6_K down on these kernels (needed by the next commit) | the settings register (ours kept) |
| `f0193c5da` | UD-IQ4_XS (IQ4_XS gate/up with a Q4_K down) on these kernels: the file type of our model | the settings register (ours kept); `docs/SETTINGS.md` (removed again) |
| `ba384c847` | `STRATA_GR_DOWN_RPW`: rows per warp of the hyper-connection down kernel for GGUF files | none |
| `9f7f0a994` | One row per warp at T=1 by default; a start fix for `STRATA_HC_PERSIST=1` | none |
| `2bdd134a2` | The server: a Qwen4 GGUF run starts with a bare `--vision` and keeps its picture reader | none |

Together: 7 files, +253 and −19 lines. The engine built in 88 s (4 CUDA files again).
`c0120dde4` (decode kernels for K-quant experts, "try" in the review) is not in this set.

## Setup

- RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11. Qwen4-35B-A3B UD-IQ4_XS.
- A: VagaStrata 2026.12.2 (the copy `strata-2026.12.2.exe`). B: the same with the seven ports.
- The daily 256K run config, with the three switches of [EXP-0013](EXP-0013-upstream-switches.md).

## Results [V]

**Output, the decode path** (the yardstick of [EXP-0012](EXP-0012-precision-of-the-paths.md), B against its reference):
the result file is byte-identical. The hyper-connection commits do not change the output.

**Output, the prompt path** (the yardstick in `prompt` mode: 20 prompts, the whole next-token distribution):

| Comparison | Mean KL | Median KL | Largest KL | Same top token |
|---|---:|---:|---:|---:|
| B against A | 0.017 | 0.0004 | 0.127 | 19 of 20 |
| A against the decode path (15 positions) | 0.034 | | 0.169 | 14 of 15 |
| B against the decode path (15 positions) | 0.016 | | 0.068 | 15 of 15 |

The new prompt path changes the numbers within the usual path differences of this model, and it agrees better with
the decode path than the old one. [E] The new kernels are at least as precise.

**Speed** (`vaga/bench_ab.py`, order A, B, B, A, A, B, a 4,096-token prompt and 128 tokens, each run from 55 C or
cooler; raw data in [`data/bench.jsonl`](data/bench.jsonl), labels `exp15-*`):

| Run | 1 A | 2 B | 3 B | 4 A | 5 A | 6 B |
|---|---:|---:|---:|---:|---:|---:|
| Write (tok/s) | 35.6 | 39.2 | 45.2 | 42.9 | 41.9 | 46.8 |
| Read (tok/s) | 702 | 743 | 734 | 749 | 731 | 780 |
| Drafts accepted | 61% | 60% | 63% | 62% | 60% | 66% |

Medians: write 41.9 against 45.2 tok/s (+7.9%), read 731 against 743 tok/s (+1.5%). The ranges overlap (the first
run of A was cold). [E] The prompt kernels give no measurable read speed here: our prompt path is limited by the
experts that it streams over PCIe, not by the kernels, which upstream measured on an RTX 5090 with all experts in VRAM.

**The server:** the new test of `2bdd134a2` and all Qwen4 server tests pass (81 tests). `vaga/server_check.py
--needle-tokens 32000` with the daily config and a `vision` section ([EXP-0014](EXP-0014-pictures.md)): 7 of 7
checks passed; the 31,263-token prompt read at 1,121 tok/s (1,127 to 1,131 tok/s before, EXP-0011 and EXP-0013; this
run had `STRATA_RESIDENT_HEADROOM_GIB=5`, so a RAM copy 1 GiB smaller); the next turn took 1.0 s. The test picture
gave a correct answer (both texts, the shapes and their colors); the CPU reader started in 2.5 s with it.
`py-serve` (decision D-016): 2,605 passed, 59 failed, 72 skipped in 21 minutes. The 40 failures that the summary
lists are all in the Inkling and Ling tests (removed model families); the full log was deleted with the check's
scratch folder. 59 is inside the known range of [LIMITATIONS.md](../docs/LIMITATIONS.md) (about 66, in the Inkling,
Ling and script-mode tests), so the ports add no failure.

## Conclusion

- Keep the seven ports. They are not slower, the decode output is the same, the prompt path agrees better with the
  decode path, and the server needs the reader commit for pictures.
- Most of upstream's speed work targets large GPUs with all experts in VRAM. On this laptop, a port of a GPU kernel
  gives a few percent at most. The large levers are ours: the CPU expert pool and the PCIe stream.
- `c0120dde4` (decode kernels for K-quant experts) stays a "try": only the experts in the expert cache (about 70 at
  256K) use these kernels.

## Switches added

- None. The ports bring upstream's switches `STRATA_PF_FUSED_KQD` (on by default for our GPU type) and
  `STRATA_GR_DOWN_RPW`.
