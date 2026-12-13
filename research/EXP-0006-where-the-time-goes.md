# EXP-0006: What limits the write speed on this laptop?

- **Date:** 2026-12-04
- **Status:** done (first profile)
- **Question:** At 256K context, where does the time of each token go: the GPU, the CPU experts, PCIe or waits?
- **Hypothesis:** The CPU expert path limits the write speed. The expert cache in VRAM is too small to matter.
- **Result:** The CPU expert pool takes about 36% of each token without the draft layer, and about 48% of each
  verify round with it. It reads RAM at only about a quarter of the RAM bandwidth. The GPU's cache work and the CPU
  pool do not overlap (wrong: see the correction below). The hypothesis is partly correct: the expert cache does matter
  when it has VRAM (53% of the expert work hits it at 440 slots, 21% at 73 slots).

## Setup

- VagaStrata 2026.12.1 (`q4_lite`, CUDA 13.0.2, sm_120). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX
  (6 P-cores, 12 E-cores), 32 GB DDR5-5600, Windows 11. Qwen4-35B-A3B UD-IQ4_XS, uniform expert profile.
- The run config: 256K context, int8 KV cache, `--resident-experts --pool-affinity p-cores`. About 19 GiB of
  free RAM at start: the RAM copy held 14.9 GiB of the 16.2 GiB of experts.
- One-shot runs with `vaga/bench.py --set-arg=--stats --env STRATA_IO_STATS=1`, 4,096-token prompt, 128 tokens.
- `--stage-timing` could not be used: it needs `--no-capture`, which runs a path without the CPU expert pool, and
  that path also refuses `--spec`.

## Results [V]

| Case | Write (tok/s) | Wall time | CPU expert pool | GPU expert cache | Cache hits | n-gram reads |
|---|---:|---:|---:|---:|---:|---|
| No draft layer | 40.1 | 24.9 ms per token | 8.9 ms per token | 440 slots, 0.70 GiB | 53% | p50 1.6 ms, p99 6.9 ms, 21% row-cache hits |
| Draft layer on (the run config) | 45.6 | 35.9 ms per round of 1.64 tokens | 17.1 ms per round | 73 slots, 0.12 GiB | 21% | p50 1.4 ms, p99 6.7 ms, 19% row-cache hits |

- The pool runs on 5 workers and the host thread, on the P-cores. `--pool-affinity measure` timed the options at
  start: all cores (11 workers) 6.30 ms, P-cores (5 workers) 5.83 ms. The engine kept the P-cores. The slower
  E-cores hold up the evenly split work.
- "R4 overlap 0 of 0 layers": the GPU's work on cache hits did not finish while the CPU pool ran.
- The n-gram table reads blocked the engine for about 0.45 to 0.53 s in total for each run of 4,224 tokens.

## Estimate [E]

- Without the draft layer, the CPU computes about 119 experts for each token (the 47% that miss the GPU cache).
  At about 1.7 MB for each IQ4_XS expert, that is about 0.2 GB in 8.9 ms: about 22 GB/s.
- Dual-channel DDR5-5600 has a peak of 89.6 GB/s. The CPU path uses about a quarter of it. So the limit is the
  compute of the CPU kernels (IQ4_XS decoding) or the waits, not the RAM bandwidth.

## Conclusion

The ways to a higher write speed, from the cheapest:

1. **A real expert profile** (Now item 2): the RAM copy and the GPU cache then hold the experts that are used most.
2. **More VRAM for expert slots at 256K:** a smaller KV format (`q4_0`, `k8v4`) frees VRAM. Test it on the new build.
3. **Faster CPU expert kernels:** for example a lossless repack of the RAM copy into an interleaved layout for
   AVX2 and AVX-VNNI, as ik_llama.cpp does with its run-time repacking. A research item.
4. **Overlap the GPU's cache work with the CPU pool.**
5. **Fewer n-gram table stalls:** a larger row cache, or a kept set of frequent rows.

## Correction (2026-12-09)

- **The overlap.** The line "R4 overlap 0 of 0 layers" does not measure a native pack. Its counter belongs to the path
  for one token, which a native pack does not use (`engine/src/core/expert_source.cpp`). The GPU computes its cache
  hits while the CPU pool runs ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)). Thus "the GPU's cache work and the
  CPU pool do not overlap" is wrong, and item 4 of the conclusion is not a gap.
- **The low read rate.** The rows of the pool wait for RAM latency: the loops did not request the weights ahead
  (`STRATA_ROW_PF` is 0 by default). With `STRATA_ROW_PF=4096`, the rows phase reads 40 to 47 GB/s, with the same
  output bits (EXP-0021). So the limit was the latency, not the compute of the kernels.

## Switches added

- None.
