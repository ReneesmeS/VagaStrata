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
| B. Make it lean | Delete what we do not compile or run; then cut the server loose from the installer code, remove HIP, split the large files | B1 done, 2026-12-06: 317 files. The multi-GPU code, the split engine and unused tools: done, 2026-12-21: 352 files. B2 to B5: Later (D-018) |
| C. Optimize | Profile, then make the slowest part faster | Now, and always |
| U. Upstream | Review each upstream release; port the commits that help here ([UPSTREAM.md](UPSTREAM.md)) | Each release (D-018) |

## Now

Do these items in this order.

1. **Speed and free RAM with about 20 GiB free at the start.** The RAM copy is then about 11 GiB, and the experts that
   fit neither there nor in the VRAM come from the model file. Done until 2026-12-22 (see the changelog): the look-ahead
   and the read-ahead (EXP-0024, EXP-0025), the zero-copy reads of the CPU pool (EXP-0027) and the RAM copy that follows
   the use ([EXP-0028](../research/EXP-0028-ram-copy-follows-the-use.md)) and the free RAM
   ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)). On the warm server with a text of another kind in each
   request, a verify window now reads about 16 instead of 68 experts from the file. Open steps:
   - **A refill by use.** After a prompt, the borrowed slots get their old experts back. A simulation on the recorded
     routing (EXP-0028) gives them the most used experts of the RAM copy instead: the expert cache then holds 60.3 to
     60.8% instead of 59.2% of the expert work [E]. About 15 lines.
   - The n-gram table rows of a window read earlier, with the same output bits (about 10% of the decode time,
     [EXP-0022](../research/EXP-0022-lossless-options.md)).
   - **The cost of the RAM copy's memory** ([EXP-0031](../research/EXP-0031-upstream-0.2.37.md)): the CPU pool needs
     about 0.6 ms less for each window when the copy is not page-locked, and about 0.2 ms less for each expert that it
     does not read from the mapped file. Find the reason, and keep the experts that do not fit into the page-locked part
     in ordinary memory while enough RAM is free.
   - Done when: these steps are measured, and kept or rejected.
2. **The CPU expert path: speed and quality.** The profile is done ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)):
   of a 36 ms verify window, the CPU pool call takes about 11 ms and the host waits about 14 ms for the GPU. The CPU
   rows wait for RAM latency: `STRATA_ROW_PF=4096` reads 40 to 47 instead of 27 to 32 GB/s, with the same output bits.
   The pool and the PCIe stream are two parallel paths for the missed experts, so a faster pool needs a smaller PCIe
   share. E-cores make the pool slower (keep `--pool-affinity p-cores`). The CPU kernels also lose precision
   ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md), decisions D-013 and D-014). Do these steps in this order:
   - Row prefetch: `STRATA_ROW_PF=4096` is in the run config of [RUN.md](RUN.md) (decision D-021), and since 2026-12-21
     the default for x86 CPUs with AVX2 and without AVX-512 (EXP-0027). The loops for two or more tokens have the
     prefetch since 2026-12-22 ([EXP-0031](../research/EXP-0031-upstream-0.2.37.md)).
   - The expert arena instead of the RAM copy (no `--resident-experts`, `--ram-keep-gib 3`, `STRATA_ARENA_PIN_GIB=12`,
     `STRATA_PIN_BY_NEED=1`, `STRATA_RESIDENT_HEADROOM_GIB=4`): measured, not in the run config of RUN.md. On the warm
     server at 256K it writes 18.1% faster and reads 30.2% faster, with a little more free RAM (EXP-0021, result 8). It
     removes the host's work before each pool call (3 to 4 ms of each window: the reads of the experts outside the RAM
     copy) and the refill from the file after a prompt. It needs about 24 GiB of free RAM at the start. With less, the
     engine waits 20 s and then reads the experts from the model file with an automatic RAM copy (EXP-0021). In the RAM
     copy mode the reads stay, and their read mode depends on the free RAM at the start (4 ms more for each window when
     they come directly from the SSD).
   - Precision: one activation scale for each 32 values on the CPU, as on the GPU. Measure the quality with the paired
     yardstick test against today and against experts on the GPU, and the speed with the window time. Then measure no
     PCIe share (`--pcie-frac 0`: 4.5% faster windows with the row prefetch). Upstream's CPU pool for its own Q4S
     format gives the same bits as the GPU (`167e597dc`), and its method fits our formats too
     ([upstream.md](../research/upstream.md)). TwinCore (arXiv 2612.28716) gets the same bits from AVX2 kernels for
     Qwen4-35B-A3B [C] ([papers.md](../research/papers.md)). With the same bits, the output does not depend on where an
     expert runs.
   - Kernels with the same output bits: the AVX-VNNI tier of Strata #7199 and the multi-token Q4_K down rows of Basalt
     #955 ([papers.md](../research/papers.md)). Check each one with `vaga\test_cpu.cmd` (the kernels against ggml, bit
     for bit) and with a fixed run (`--pcie-frac 0` runs give the same output each time), and measure the window time.
     The scales in registers of #8693 are ported (EXP-0027).
   - Done when: each step is measured and kept or rejected, and the CPU expert path is as precise as the GPU path, or
     we know why it cannot be without a large loss of speed.

## Next

Measure the items of this list together in one session where possible (the KV format, llama.cpp), so that the
runs stay few (D-012).

- **A more precise write-speed measurement on a warm server.** With 3 + 3 sessions, the 95% range of the write speed
  was −8.4 to +7.3% ([EXP-0016](../research/EXP-0016-warm-benchmark-resolution.md)). The write speed falls about 7%
  from the first to the last request of a session ([E] heat). Try a rest for the CPU between sessions, fewer
  requests in a session, or more sessions; then measure A/A again. For the CPU path, the window time of one-shot runs
  with `--pcie-frac 0` is a closer measure: such runs give the same output each time, and their window times agreed
  within 0.4% ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)).
  - Done when: the write-speed range of an A/A comparison is about ±3%, or we know why it cannot be.
- **More experts in the RAM copy.** A copy 1.04 GiB larger (15.04 instead of 14.00 of 16.14 GiB) wrote 19% faster
  with 67 expert slots ([EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). With the KV cache in RAM, the shared GPU
  memory limits the copy to about 13.1 GiB, and the expert cache holds about 3.2 GiB of experts
  ([EXP-0030](../research/EXP-0030-dflash2.md)). The expert arena with a pin cap holds all experts in RAM and is
  faster, but only with about 24 GiB of free RAM at the start
  ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md), Now item 1). Open: a mode that keeps more experts in
  RAM with about 20 GiB of free RAM at the start, and the uniform expert profile.
  - Done when: the run config of RUN.md has the fastest mode for a start with about 20 GiB and with about 24 GiB of
    free RAM, and the profile is measured and kept or changed.
- **`--expert-cache-per-layer` on the setup of EXP-0019** (a Strata fork on Windows reports 46 to 87% hits with it
  [C]).
- **Ports from upstream v0.2.29 to v0.2.34** ([upstream.md](../research/upstream.md)). From v0.2.31 to v0.2.34, to try:
  `--spec-long-ctx` (`37fa448c6` and four more commits), and the pull request #10251 (`--aux-cpus` on Windows). From
  v0.2.29 and v0.2.30: the server fixes `1a8001cf7`, `7904b010e` and `2e2190a2e`, the compiler fix `d6712de45`, and the
  web chat fixes of v0.2.30 (`2ab986f25`, `dac61886c`, `c1fb2a037`, `3da252681`, `f9fe657af`); to try: `eae0e2f63` and
  `188b6b1f0` (n-gram table reads), `61aa7b809` (the draft layer), and the pull request #8456 (the n-gram table through
  the Windows file cache; closed on 2026-12-08 for housekeeping, its code is still available).
  - Done when: each one is ported and measured, or rejected in [upstream.md](../research/upstream.md).
- **Review each upstream release** with `vaga/upstream_digest.py` ([UPSTREAM.md](UPSTREAM.md)).
- **A smaller KV format at 256K** (`k8v4`: 816 instead of 1,056 bytes for each cell). With the KV cache in RAM, a
  smaller format gives the RAM copy about 0.6 GiB more ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). int8 and fp8
  show no significant perplexity change against fp16 (EXP-0012); measure a smaller format the same way. Basalt measured
  `k8v5` at about the KLD of `int8` against BF16 (0.0716 against 0.0714) [C]. Upstream #8981 withdrew its comparison of
  a 4-bit and an `int8` KV cache on 2026-12-11.
  - Done when: speed and quality (the paired yardstick test) are measured on the new build.
- **An expert profile that counts the prompt too** ([EXP-0009](../research/EXP-0009-expert-profile.md): a profile
  from generated text only made prompt reading 11% slower).
- **Try upstream pull requests** #7812 (batched router), #7951 (hyper-connection kernels), the kernel part of #7916
  (all three are opt-in parts of #8211 in upstream `main` now), the v0.2.28 commit
  `c0120dde4` (decode kernels for K-quant experts), and the later commits `de8d8c508` (drafts for structured output)
  and `162e5e90c` (no Volta kernel bodies in our binary). The switches of #7916 and #8017 are measured
  ([EXP-0013](../research/EXP-0013-upstream-switches.md)).
  - Done when: each one is measured here and is ported or rejected in [upstream.md](../research/upstream.md).
- **Measure llama.cpp again** on a new build (b13568 or later: it has #33682, which changes its long-context write
  speed, the Windows changes for experts in RAM, #33612 and #33966, #33963, the expert cache lookup inside the CUDA
  graph, and DFlash2 for Qwen4-35B-A3B, #33695).
- **The Qwen4 Loop adapter** (a looped transformer: two passes for each token). Our `q4_lite` build has the code.
  It needs a 147 MB file.
  - Done when: its quality and speed on this laptop are in an experiment file.

## Later

- **Phase B2 to B5.** Each step is a separate change with the checks of D-016.
  - B2: Cut `serve` loose from `strata_control` and `strata_cli`. Then remove the installer (`terminal/setup.py`),
    the launcher, the Control code and their tests, and the Python code of the removed model families (dialects,
    tokenizers, Control modules, and the two tests whose helpers other tests import). Remove the launch settings of
    Ling-3.2-Air from the settings register (`terminal/data/settings-register.json`) with the launcher code. The tools
    that only the installer runs go too, with `engine/third_party/strata-gguf-py` (39,000 lines).
  - B3: Remove HIP (it is inside the shared CUDA sources and in about 290 lines of CMake). The multi-GPU layer (`mgpu`),
    `tp` and the split engine (`split`, `sfnx`) are removed (2026-12-21); the parts of the server and of Control for
    that engine (`split_engine`, `refuse_for_split`) go with step B2.
  - B4: Split `generate.cpp` (about 26,000 lines) and `server.py` (about 10,000 lines). Do this late: upstream
    commits do not apply to code that moved.
  - B5: Remove the switches that our runs never read, and the issue numbers in code comments. Put each test next to
    the code that it tests.
- **Research** (see [papers.md](../research/papers.md)): faster CPU expert kernels (a lossless repack of the RAM
  copy for AVX2 and AVX-VNNI); a split of the missed experts between the CPU pool and the PCIe stream that follows
  their progress (Apto, arXiv 2610.23006; the GPU already computes its cache hits while the pool runs, EXP-0021);
  expert prefetch (PDScope); an expert subset for each request (KEEP); the KV cache format that Qwen4 was trained for
  (NVFP4).
- **Upstream's `.strata` engine** (`strata-q4-lite`). Upstream's Qwen4 work moved there. Phase B1 removed its code
  from our tree: build it in an upstream worktree (`git worktree add <folder> upstream/main`). It reads only
  upstream's own model files (about 20 GB, a new download, D-012). Upstream's general engine with the GGUF file is as
  fast as ours ([EXP-0031](../research/EXP-0031-upstream-0.2.37.md)). Done when: an experiment shows if the `.strata`
  engine is faster or better here than our engine with the GGUF file.
- **New models** as they come out, by the paths of [NEW_MODEL.md](NEW_MODEL.md): a restored upstream family, a new
  Qwen4 shape, or llama.cpp first for a new architecture.
- **Smaller files of the same model.** ISTA-DASLab's GSQ-RCO files: IQ3_S 16.6 GB, IQ3_XXS 15.5 GB, against 20.5 GB
  for UD-IQ4_XS ([papers.md](../research/papers.md)). More experts fit in RAM and VRAM. They need the IQ1 to IQ3
  expert kernels of upstream #8211, a new download (D-012) and the yardstick. Done when: speed and quality of one
  file are in an experiment file.
- **A dense path in the engine.** Only if measurements show a large gain over llama.cpp for a dense model.
