# Roadmap

This page is the plan of the fork. It has three parts: **Now**, **Next** and **Later**.
Each item has a "Done when" line. When an item is done, move it to the [changelog](../CHANGELOG.md).
The reasons for the direction are in [DECISIONS.md](DECISIONS.md).

## Goal

The fastest inference of the models that are chosen for one laptop with an 8 GB RTX 50 GPU and 32 GB of RAM:
MoE, dense and looped models ([D-011](DECISIONS.md)). The current model is Qwen4-35B-A3B. The code stays small,
clear and measured, and the work keeps the wear on the hardware low ([D-012](DECISIONS.md)).

## Phases

| Phase | Content | State |
|---|---|---|
| 0. Sync | Merge upstream v0.2.27 and check it | Done, 2026-12-04: the last merge (D-018) |
| A. Delete | Remove the parts that we do not use | Done, 2026-12-04: 8,715 to 3,264 files |
| B. Make it lean | Delete what we do not compile or run; then cut the server loose from the installer code, remove HIP and the multi-GPU code, split the large files | B1 done, 2026-12-06: 317 files. B2 to B5: Later (D-018) |
| C. Optimize | Profile, then make the slowest part faster | Now, and always |
| U. Upstream | Review each upstream release; port the commits that help here ([UPSTREAM.md](UPSTREAM.md)) | Each release (D-018) |

## Now

Do these items in this order.

1. **The CPU expert path: speed and quality.** The CPU expert pool takes 36 to 48% of each token, at about a quarter
   of the RAM bandwidth ([EXP-0006](../research/EXP-0006-where-the-time-goes.md)). Its kernels also lose precision
   ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md), decisions D-013 and D-014).
   - Profile the pool: the jobs in each layer and the idle time of each worker. [E] The pool takes one whole expert as
     one job (`engine/src/kernels/cpu/pool.cpp`). One token gives the CPU about 3 experts in each layer (EXP-0006: 119
     for each token, 40 layers), and the pool has 6 threads. Then about half of the threads wait, and each layer
     waits for its slowest expert. This can explain the low bandwidth, and why the E-cores make the pool slower.
   - If workers wait: split each expert into slices of rows. Each output row is still computed by one thread, so the
     output stays bit-exact. Measure the speed with `vaga/bench_ab.py`, and check that the yardstick result file
     does not change.
   - Precision: with 11 to 16% of the expert work on the GPU, the perplexity was 2.5% lower (significant, t −3.3;
     agent text −11%). The CPU kernels quantize the activations with one scale for each 256 values (Q8_K). In daily
     use the CPU computes about two thirds of the expert work. Find where the GPU path and the CPU path differ
     (activation scales, sums, order). Try finer scales on the CPU (for example one scale for each 32 values), and
     measure the quality with the paired yardstick test and the speed with `vaga/bench_ab.py`.
   - Then the faster CPU kernels of the research list (Later).
   - Done when: the profile is in an experiment file; the split is measured and kept or rejected; and the CPU expert
     path is as precise as the GPU path, or we know why it cannot be without a large loss of speed.

## Next

Measure the items of this list together in one session where possible (the KV format, the draft layer,
llama.cpp), so that the runs stay few (D-012).

- **A more precise write-speed measurement on a warm server.** With 3 + 3 sessions, the 95% range of the write speed
  was −8.4 to +7.3% ([EXP-0016](../research/EXP-0016-warm-benchmark-resolution.md)). The write speed falls about 7%
  from the first to the last request of a session ([E] heat). Try a rest for the CPU between sessions, fewer
  requests in a session, or more sessions; then measure A/A again. The speed parts of Now item 1 need it.
  - Done when: the write-speed range of an A/A comparison is about ±3%, or we know why it cannot be.
- **More experts in the RAM copy.** A copy 1.04 GiB larger (15.04 instead of 14.00 of 16.14 GiB) wrote 19% faster
  ([EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). Measure the cost of the 4 GiB RAM headroom and of the
  uniform expert profile with the warm benchmark. The shared GPU memory limits the copy to about 15 GiB.
  - Done when: each of the two is measured and kept or changed.
- **Review each upstream release** with `vaga/upstream_digest.py` ([UPSTREAM.md](UPSTREAM.md)).
- **Our fix of the start failures against upstream #8207** (page-locking in 1 GiB pieces,
  [EXP-0011](../research/EXP-0011-commit-double-charge.md)). When upstream merges #8207, measure both and keep the
  better one (D-018). Our fix reads prompts 2.6% slower than a copy that the driver allocates.
  - Done when: the better solution is in the daily build.
- **The value of the draft layer on the new build.** At 256K it adds only 0 to 13%.
  - Done when: we know if its VRAM does more as expert slots or as KV space.
- **A smaller KV format at 256K** (`q4_0`, `k8v4`) for more expert slots ([EXP-0006](../research/EXP-0006-where-the-time-goes.md)).
  int8 and fp8 show no significant perplexity change against fp16 (EXP-0012); measure a smaller format the same way.
  - Done when: speed and quality (the paired yardstick test) are measured on the new build.
- **An expert profile that counts the prompt too** ([EXP-0009](../research/EXP-0009-expert-profile.md): a profile
  from generated text only made prompt reading 11% slower).
- **Try upstream pull requests** #7812 (batched router), #7951 (hyper-connection kernels), the kernel part of #7916
  and #7786 (IQ4_NL draft layer), the v0.2.28 commit `c0120dde4` (decode kernels for K-quant experts), and the later
  commits `de8d8c508` (drafts for structured output) and `162e5e90c` (no Volta kernel bodies in our binary). The
  switches of #7916 and #8017 are measured ([EXP-0013](../research/EXP-0013-upstream-switches.md)).
  - Done when: each one is measured here and is ported or rejected in [upstream.md](../research/upstream.md).
- **Measure llama.cpp again** on a new build (b13023 or later; llama.cpp #33682 changes its long-context write speed).
- **The Qwen4 Loop adapter** (a looped transformer: two passes for each token). Our `q4_lite` build has the code.
  It needs a 147 MB file.
  - Done when: its quality and speed on this laptop are in an experiment file.

## Later

- **Phase B2 to B5.** Each step is a separate change with the checks of D-016.
  - B2: Cut `serve` loose from `strata_control` and `strata_cli`. Then remove the installer (`terminal/setup.py`),
    the launcher, the Control code and their tests, and the Python code of the removed model families (dialects,
    tokenizers, Control modules, and the two tests whose helpers other tests import). Prune the settings register
    (`terminal/data/settings-register.json`), and restore its two consistency tests.
  - B3: Remove HIP (it is inside the shared CUDA sources and in about 290 lines of CMake) and the multi-GPU code
    (`engine/src/mgpu`, `split`, `tp`: about 32,000 lines).
  - B4: Split `generate.cpp` (about 26,000 lines) and `server.py` (about 10,000 lines). Do this late: upstream
    commits do not apply to code that moved.
  - B5: Remove the switches that our runs never read, and the issue numbers in code comments. Put each test next to
    the code that it tests.
- **Research** (see [papers.md](../research/papers.md)): faster CPU expert kernels (a lossless repack of the RAM
  copy for AVX2 and AVX-VNNI); overlap of the GPU's cache work with the CPU pool; expert prefetch (PDScope);
  an expert subset for each request (KEEP); the KV cache format that Qwen4 was trained for (NVFP4).
- **Upstream's `.strata` engine** (`strata-q4-lite`). Upstream's Qwen4 work moved there. Phase B1 removed its code
  from our tree: build it in an upstream worktree (`git worktree add <folder> upstream/main`). It reads only
  upstream's own model files (about 20 GB, a new download, D-012). Done when: an experiment shows if it is faster or
  better here than our engine with the GGUF file.
- **New models** as they come out, by the paths of [NEW_MODEL.md](NEW_MODEL.md): a restored upstream family, a new
  Qwen4 shape, or llama.cpp first for a new architecture.
- **A dense path in the engine.** Only if measurements show a large gain over llama.cpp for a dense model.
