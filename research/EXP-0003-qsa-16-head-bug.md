# EXP-0003: The QSA prompt kernels on a 16-head shape

- **Date:** 2026-12-04
- **Status:** done. Fixed upstream in v0.2.26.
- **Question:** Why do prompts fail with a quantized KV cache on the Qwen4 shape?
- **Result:** Two prompt kernels had the 24-head size of Qwen3.8-Flash-Next written in.

## The fault

- `split_q_kernel` and `gate_attn_kernel` in `engine/src/prefill/kernels.cu` used `24 * 256` values for each token.
- Qwen4-35B-A3B has 16 query heads. On its shape, `gate_attn` wrote 2,048 values past the end of every row.
- The engine runs `gate_attn` as a separate pass when the KV cache is quantized.
- The result was non-finite logits (engine error #879) on prompts longer than about 1,100 tokens. [C]
  The fault was found on an AMD gfx1100 card by the author of upstream PR #7835.

## Fix

- This fork took upstream PR #7835 (by wedonotuse): the kernels take the head count and the head width from the
  compiled shape. A test for the 16-head shapes went into `engine/src/prefill/pf_cover_test.cu`.
- Upstream fixed the same fault in another way (commit c1b6a2cb8, by seankoji, in v0.2.26):
  `CompiledQsaQueryRows` gives the sizes from the compiled shape.
- The sync to v0.2.27 uses the upstream fix and keeps the test (see [EXP-0005](EXP-0005-sync-0.2.27.md)).

## Lesson

- A size that is written into a kernel is a fault for every other shape.
- Keep more than one shape of the model family able to compile, and test each shape.
