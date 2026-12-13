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

1. **The CPU expert path: speed and quality.** The profile is done ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)):
   of a 36 ms verify window, the CPU pool call takes about 11 ms and the host waits about 14 ms for the GPU. The CPU
   rows wait for RAM latency: `STRATA_ROW_PF=4096` reads 40 to 47 instead of 27 to 32 GB/s, with the same output bits.
   The pool and the PCIe stream are two parallel paths for the missed experts, so a faster pool needs a smaller PCIe
   share. E-cores make the pool slower (keep `--pool-affinity p-cores`). The CPU kernels also lose precision
   ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md), decisions D-013 and D-014). Do these steps in this order:
   - Row prefetch: `STRATA_ROW_PF=4096` is in the run config of [RUN.md](RUN.md) (decision D-021). Make it the default
     for CPUs without AVX-512, and add a prefetch to the loops for two or more tokens (the Q4_K down rows have none
     there).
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
     PCIe share (`--pcie-frac 0`: 4.5% faster windows with the row prefetch).
   - Kernels with the same output bits: the AVX-VNNI tier of Strata #7199, the scales in registers of #8693, and the
     multi-token Q4_K down rows of Basalt #955 ([papers.md](../research/papers.md)). Check each one with a fixed run
     (`--pcie-frac 0` runs give the same output each time) and measure the window time.
   - Done when: each step is measured and kept or rejected, and the CPU expert path is as precise as the GPU path, or
     we know why it cannot be without a large loss of speed.

## Next

Measure the items of this list together in one session where possible (the KV format, the draft layer,
llama.cpp), so that the runs stay few (D-012).

- **A more precise write-speed measurement on a warm server.** With 3 + 3 sessions, the 95% range of the write speed
  was −8.4 to +7.3% ([EXP-0016](../research/EXP-0016-warm-benchmark-resolution.md)). The write speed falls about 7%
  from the first to the last request of a session ([E] heat). Try a rest for the CPU between sessions, fewer
  requests in a session, or more sessions; then measure A/A again. For the CPU path, the window time of one-shot runs
  with `--pcie-frac 0` is a closer measure: such runs give the same output each time, and their window times agreed
  within 0.4% ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)).
  - Done when: the write-speed range of an A/A comparison is about ±3%, or we know why it cannot be.
- **More experts in the RAM copy.** A copy 1.04 GiB larger (15.04 instead of 14.00 of 16.14 GiB) wrote 19% faster
  with 67 expert slots ([EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). With the KV cache in RAM, the shared GPU
  memory limits the copy to about 12.7 GiB, and the expert cache holds about 2.5 GiB of experts
  ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). The expert arena with a pin cap holds all experts in RAM and is
  faster, but only with about 24 GiB of free RAM at the start
  ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md), Now item 1). Open: a mode that keeps more experts in
  RAM with about 20 GiB of free RAM at the start, and the uniform expert profile.
  - Done when: the run config of RUN.md has the fastest mode for a start with about 20 GiB and with about 24 GiB of
    free RAM, and the profile is measured and kept or changed.
- **Less free RAM with the KV cache in RAM.** During a request, the server keeps 2.9 GiB less RAM free
  ([EXP-0019](../research/EXP-0019-kv-in-ram.md)): the mapped pages of the borrowed experts stay in the working set
  until the refill ends, and those of the experts outside the RAM copy stay always. A larger RAM headroom does not
  help. Release the mapped pages of each file read after use (`FileExpertSource::release`, now only for some
  paths), and measure the free RAM and the speed.
  - Done when: the lowest free RAM during a request is about that of the KV cache in VRAM, or we know the cost.
- **`--expert-cache-per-layer` on the setup of EXP-0019** (a Strata fork on Windows reports 46 to 87% hits with it
  [C]).
- **Ports from upstream v0.2.29** ([upstream.md](../research/upstream.md)): the server fixes `1a8001cf7`,
  `7904b010e`, `2e2190a2e` and `a16119dac`, and the compiler fix `d6712de45`; to try: `eae0e2f63` and `188b6b1f0`
  (n-gram table reads), `61aa7b809` (the draft layer), and the pull requests #8693 (CPU pool; its part for us is in
  Now item 1) and #8456 (the n-gram table through the Windows file cache). Upstream closed both on 2026-12-08 for
  housekeeping, not as a rejection; their code is still available.
  - Done when: each one is ported and measured, or rejected in [upstream.md](../research/upstream.md).
- **Review each upstream release** with `vaga/upstream_digest.py` ([UPSTREAM.md](UPSTREAM.md)).
- **Our fix of the start failures against upstream #8207** (page-locking in 1 GiB pieces,
  [EXP-0011](../research/EXP-0011-commit-double-charge.md)). Upstream closed #8207 on 2026-12-08 for housekeeping. If
  upstream takes it later, measure both and keep the better one (D-018). Our fix reads prompts 2.6% slower than a copy
  that the driver allocates.
  - Done when: the better solution is in the daily build.
- **The draft layer: window and precision.** The draft layer of 2026-12-07 with `--spec 3` writes about 8% faster
  than the old one with `--spec 2` ([EXP-0020](../research/EXP-0020-draft-layer-1207.md)). With the KV cache in RAM, it
  takes 324 MiB of VRAM (about 200 expert slots). Measure `--spec 4` with `--spec-min-p 0.5`, and IQ4_NL experts
  (`terminal/tools/qwen4_mtp_rt.py`, upstream #7786) instead of Q2_0.
  - Done when: the window and the expert format of the draft layer are measured and the best one is in the run
    config of [RUN.md](RUN.md).
- **A smaller KV format at 256K** (`k8v4`: 816 instead of 1,056 bytes for each cell). With the KV cache in RAM, a
  smaller format gives the RAM copy about 0.6 GiB more ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). int8 and fp8
  show no significant perplexity change against fp16 (EXP-0012); measure a smaller format the same way. Two benchmarks
  on 8 GB laptops with upstream 0.1.77 used a 4-bit KV cache at 256K; one reports 92.6 against 60.6 tok/s for `int8`,
  with the same needle results (upstream #8981, #8953 [C]).
  - Done when: speed and quality (the paired yardstick test) are measured on the new build.
- **An expert profile that counts the prompt too** ([EXP-0009](../research/EXP-0009-expert-profile.md): a profile
  from generated text only made prompt reading 11% slower).
- **Try upstream pull requests** #7812 (batched router), #7951 (hyper-connection kernels), the kernel part of #7916
  (all three are opt-in parts of #8211 in upstream `main` now) and #7786 (IQ4_NL draft layer), the v0.2.28 commit
  `c0120dde4` (decode kernels for K-quant experts), and the later commits `de8d8c508` (drafts for structured output)
  and `162e5e90c` (no Volta kernel bodies in our binary). The switches of #7916 and #8017 are measured
  ([EXP-0013](../research/EXP-0013-upstream-switches.md)).
  - Done when: each one is measured here and is ported or rejected in [upstream.md](../research/upstream.md).
- **Measure llama.cpp again** on a new build (b13085 or later, released since 2026-12-09: it has #33682, which changes
  its long-context write speed, and the Windows changes for experts in RAM, #33612 and #33966).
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
  copy for AVX2 and AVX-VNNI); a split of the missed experts between the CPU pool and the PCIe stream that follows
  their progress (Apto, arXiv 2610.23006; the GPU already computes its cache hits while the pool runs, EXP-0021);
  expert prefetch (PDScope); an expert subset for each request (KEEP); the KV cache format that Qwen4 was trained for
  (NVFP4).
- **Upstream's `.strata` engine** (`strata-q4-lite`). Upstream's Qwen4 work moved there. Phase B1 removed its code
  from our tree: build it in an upstream worktree (`git worktree add <folder> upstream/main`). It reads only
  upstream's own model files (about 20 GB, a new download, D-012). Done when: an experiment shows if it is faster or
  better here than our engine with the GGUF file.
- **New models** as they come out, by the paths of [NEW_MODEL.md](NEW_MODEL.md): a restored upstream family, a new
  Qwen4 shape, or llama.cpp first for a new architecture.
- **Smaller files of the same model.** ISTA-DASLab's GSQ-RCO files: IQ3_S 16.6 GB, IQ3_XXS 15.5 GB, against 20.5 GB
  for UD-IQ4_XS ([papers.md](../research/papers.md)). More experts fit in RAM and VRAM. They need the IQ1 to IQ3
  expert kernels of upstream #8211, a new download (D-012) and the yardstick. Done when: speed and quality of one
  file are in an experiment file.
- **The DFlash2 drafter** (opt-in in upstream v0.2.29; a 0.8 GB file). Two 8 GB laptops report 57 to 110 tok/s with
  it on Linux or WSL2, and one with our GPU 100 to 113 tok/s on Windows 11 (upstream #8953, engine 0.1.77, other
  settings too) [C]. Our tree has the DFlash2 code of Qwen3.8-Flash-Next. The Qwen4 part is upstream `61c21fece`
  (+875 and −164 lines; a dry run applies it to our tree except one removed SYCL file), then `718e439e4` and the
  commits between them. Upstream still changes it often. Done when: it is measured here against the draft layer of
  2026-12-07, or rejected.
- **A dense path in the engine.** Only if measurements show a large gain over llama.cpp for a dense model.
