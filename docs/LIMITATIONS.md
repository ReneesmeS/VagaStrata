# Limitations

This page lists the known limits of this fork, with their causes.
Update this page when a limit changes. Tags: **[V]** measured or read by us, **[C]** a claim by others.

Test machine: RTX 5060 Laptop GPU 8 GB (sm_120), Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.

## Scope

- **One model family now.** The engine runs the Qwen4 family. The build compiles one shape (`q4_lite`, which is
  Qwen4-35B-A3B). Other families can come back from upstream, and llama.cpp runs the other models
  (see [NEW_MODEL.md](NEW_MODEL.md)). The engine has no general path for dense models. [V]
- **NVIDIA only.** The fork builds and tests only the CUDA backend. SYCL and Metal are removed. The HIP code stays
  inside the shared CUDA sources until Phase B; it is not built or tested (see the [roadmap](ROADMAP.md)). [V]
- **One machine class.** We test only the machine above, on Windows 11. A Linux build is not tested. [V]
- **Pictures cost RAM and speed while the reader runs.** The CPU picture reader (`vagastrata-vision.exe`) works with this
  model: 4.6 to 6.6 s for a picture when the reader must start, 1.4 s from the cache, about 300 tokens of context,
  and 0.98 GiB of RAM while it runs. While it is loaded (idle), the write speed is about 9% lower and the read speed
  about 3% lower ([EXP-0018](../research/EXP-0018-pictures-run-config.md)); with `"elastic": true` it stops after
  `elastic_idle_s` seconds without a picture (60 s in [RUN.md](RUN.md)). The GPU reader needs 1.1 GiB of VRAM, which the 256K config does not
  have free ([EXP-0014](../research/EXP-0014-pictures.md)). With the KV cache in RAM, the loaded reader's RAM comes from
  the 2.3 to 3.0 GiB that stay free during a request ([EXP-0019](../research/EXP-0019-kv-in-ram.md)) [E]. [V]

## Build

- **CUDA toolkit version.** Use CUDA 13.0.x. Do not use 13.2.0 or 13.2.1: upstream reports that they make wrong
  code for sm_120, and that 13.2.2 is correct. [C] CUDA 12.9 and 13.0 also make wrong code for one pattern: a byte
  store of the bits of an FP16 value (upstream `d6712de45`). Our tree has it in two kernels that the run config of RUN.md does
  not run; the port of the fix is in the [roadmap](ROADMAP.md). [V]
- **Visual Studio.** CUDA 13.0 to 13.2 accept only Visual Studio 2022 (version 17). [V]

## Memory (8 GB VRAM, 32 GB RAM)

- **Do not page-lock all experts.** The default expert arena page-locks all experts (about 16 GiB) in RAM.
  Windows refuses that on a 32 GB machine. Two modes work: the RAM copy (`--resident-experts`: a page-locked copy of
  most experts, 4 GiB of RAM free after the copy at the start), and the arena with a pin cap (`STRATA_ARENA_PIN_GIB=12`
  with `STRATA_PIN_BY_NEED=1`: all experts in RAM, at most 12 GiB page-locked, the rest locked in the working set). On
  the warm server at 256K the arena wrote 18.1% faster and read 30.2% faster, with a little more free RAM
  ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). The arena needs about 24 GB of free RAM at the start;
  with `--ram-keep-gib 3`, the engine uses it only if 3 GiB stay free, else it falls back to a RAM copy after 20 s. [V]
- **Conversation cache off.** Set `--conversation-cache-mib 0` for the server. The default cache takes up to
  8 GiB of RAM, and then Windows cannot page-lock the RAM copy. [V]
- **Little free commit after a start.** A good start leaves only 0.6 to 0.9 GiB of the Windows commit limit free.
  A program that needs much more memory during a session can then fail. Close large programs before a long
  session. [V]
- **Page-locked memory (fixed in 2026.12.2).** Version 2026.12.1 stopped in 6 of 49 starts on 2026-12-04 with
  `pinned-memory-exhausted`: a refused page-locked allocation of the RAM copy kept its commit charge, and the copy was
  then charged a second time. The engine now allocates the copy first and registers it with the driver afterwards,
  when the free commit is short ([EXP-0011](../research/EXP-0011-commit-double-charge.md)). On this machine that is
  every start. A registered copy makes the read speed 2.6% lower (4K prompt); the write speed does not change. [V]
- **The RAM copy is at most about 15 GiB, or 12.7 GiB with the KV cache in RAM (fixed: the start with much free RAM).**
  Windows charges page-locked memory to a pool of shared GPU memory that all GPUs share: 18,311 MiB here, and the
  desktop on the integrated GPU uses about 1.4 GiB of it. The 2026.12.3 engine did not start with much free RAM: its
  whole RAM copy (16.14 GiB) filled the pool ([EXP-0016](../research/EXP-0016-warm-benchmark-resolution.md)). The engine
  now sizes the copy to the pool's free part minus 1 GiB, so the copy is at most about 15.0 GiB on this laptop, also
  with all programs closed ([EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). With the KV cache in page-locked RAM
  (`--kv-resident`), the pool also holds the KV cache, and the copy is at most about 12.7 GiB
  ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Less free RAM with the KV cache in RAM.** A prompt borrows about 1,300 expert slots for its buffers. After the
  prompt, the engine fills them again from the model file, and the mapped pages stay in its working set until the refill
  ends. `STRATA_FILE_RELEASE=1` then moves them to the standby list, where they count as free. The experts outside the
  RAM copy also come from the mapping, and their pages stay. With 23 to 24 GiB free at the start, the lowest free RAM
  during a request was 2.3 to 3.0 GiB (5.0 to 5.5 GiB with the KV cache in VRAM). Without `STRATA_FILE_RELEASE=1`, the
  test tool stopped the server at 1.5 GiB. A larger `STRATA_RESIDENT_HEADROOM_GIB` does not help: the smaller RAM copy
  only gives more mapped pages ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Speed depends on free RAM.** With less free RAM, the RAM copy holds fewer experts, and the engine reads the
  rest from the SSD. Close large programs before a long session. Compare speeds only between runs with the same
  free RAM. [V]
- **The read mode of the experts outside the RAM copy depends on the free RAM at the start.** After the RAM copy is
  built, the engine reads the experts outside it through the file cache only if the free RAM is at least 4 GiB more
  than their size (3.6 GiB with the KV cache in RAM). Else it reads them directly from the SSD, and the host thread
  reads alone while the pool waits: 6.6 instead of 1.3 ms for each verify window, a 4 ms slower window and a 17%
  slower prompt read in one run each ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). The 256K run
  config with about 24 GiB free at the start is near this limit [E]. `STRATA_UNBUFFERED_LOAD=0` forces the file cache.
  The expert arena (above) reads no experts from the file during decode. [V]
- **The test tools need about 24 GB of free RAM at the start.** The test tools stop the server when free RAM falls
  below 1.5 GiB (AGENTS.md rule 8). A prompt reads the experts outside the RAM copy through the mapped model file,
  and free RAM falls by up to their size [E]. With the KV cache in RAM, the lowest free RAM during a request was 21.2 to
  21.5 GiB below the free RAM at the start, with 4K and 24K prompts ([EXP-0019](../research/EXP-0019-kv-in-ram.md)), so
  `vaga/bench_warm.py` waits for 24 GiB. With the KV cache in VRAM, 19.6 GiB at the start was enough for a 32K-token
  prompt in `vaga/server_check.py` (7 of 7 checks), and 17.0 and 17.9 GiB were not (2026-12-06). [V]
- **Draft layer at 256K.** With the whole int8 KV cache in VRAM at 256K, only about 1.6 GiB of VRAM is free, and the
  engine removes the draft layer. `STRATA_MTP_KEEP=1` keeps it. With the KV cache in RAM (`--kv-resident 20480`), about
  3 GiB of VRAM is free for the expert cache and the draft layer. [V]
- **The expert cache at 256K.** With the whole KV cache in VRAM, the expert cache holds about 70 of the 10,240 experts,
  and nearly all experts run on the CPU. With the KV cache in RAM (`--kv-resident 20480`), it holds about 1,610 experts,
  and 60 to 75% of the expert work of a written token hits it ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **No KV growth at 256K.** `--kv-grow` needs every expert in RAM, and the RAM copy mode does not have that. The KV
  cache in RAM works: with `--kv-resident 20480`, the whole KV cache (2.58 GiB at 256K) is in page-locked RAM, and
  20,480 cells of each QSA layer stay in VRAM. At 24K, 94% of the KV reads hit VRAM. The output does not change
  ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Context.** At 512K context, the int8 KV cache alone needs about 5.2 GiB (10,560 bytes for each token), so it
  does not fit in 8 GB of VRAM. The `q4_0` KV cache needs about 2.8 GiB at 512K. With `--kv-resident`, the 5.2 GiB go
  to page-locked RAM, and the RAM copy is about 2.6 GiB smaller than at 256K. We did not test it. [E]

## Output

- **MTP changes the text a little.** With the draft layer on, the output is not bit-identical to the output
  without it. Near-ties can change. Each token is still the top choice of the model. [V]
- **The answers change between requests.** In one server, the same prompt gives other probabilities in each
  request. Two adaptive parts of the engine cause it ([EXP-0010](../research/EXP-0010-quality-gate.md)):
  - the adaptive tier moves experts into the expert cache, and the GPU and the CPU compute an expert differently;
  - the draft policy chooses the verify windows from measured times;
  - the PCIe share: with a page-locked RAM copy, the GPU computes a share of the missed experts, and the engine
    measures this share in the first request ([EXP-0011](../research/EXP-0011-commit-double-charge.md)).

  With `--adapt-swaps 0`, without drafts and with a fixed `--pcie-frac`, the answers are bit-identical. Prompt reuse does not change them.
  With `--pcie-frac 0` (no PCIe share), eight one-shot runs of one prompt gave the same output, also with drafts and
  the adaptive tier ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)).
  The run config of [RUN.md](RUN.md) accepts this (decision [D-015](DECISIONS.md)).
  One-shot runs also differ, through the measured CPU share of prompt reading (`STRATA_PREFILL_CPU_SHARE=0` fixes
  it). llama.cpp repeats its answers exactly. [V]
- **The output depends on the code path.** Paths that should give the same numbers differ by a mean KL of about
  0.05 on the yardstick texts: the int8 KV cache against fp16, and a share of the experts on the GPU against the
  CPU. With the int8 KV cache, about one token in 15 gets another top choice, but the perplexity does not change
  significantly ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md)). The read path of a short prompt (the verify windows or the batched prompt path) also
  changes the answer. [V]
- **`--expert-cache 0` is not "off".** With an expert profile in the run config, the engine reads it as `auto`. [V]
- **Use the n-gram table.** Always give `--ple-gguf <shard 2>`. Without the n-gram table, every result changes. [V]

## Speed

- **Slow first token in a one-shot run.** A one-shot run builds the RAM copy at start (10 to 18 s).
  The server builds it one time. [V]
- **Uniform expert profile.** The expert profile is uniform, not traced from real use.
  The expert cache therefore does not know at the start which experts are used most. The adaptive tier learns them:
  with the KV cache in RAM, the hit rate rose from about 60 to 75% in the first requests of a server, and the first
  request after a start wrote about 20% slower than the later ones ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Long prompts slow the write speed.** The write speed falls as the conversation gets long. [V]
- **The CPU expert rows wait for RAM latency.** The hardware prefetcher stops at each 4 KiB page, and the default
  build requests no weights ahead (`STRATA_ROW_PF` is 0). The rows phase of the CPU pool then reads 27 to 32 GB/s;
  with `STRATA_ROW_PF=4096`, 40 to 47 GB/s, with the same output bits. A faster pool also needs a smaller PCIe share:
  else the GPU waits for the PCIe stream ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). The run config
  of [RUN.md](RUN.md) sets it (decision D-021); the engine's default is still 0. [V]
- **E-cores make the CPU expert pool slower.** On Windows on this laptop, 12 E-core workers or 17 workers on all cores
  read 19 to 20 GB/s in the rows phase, against 40 GB/s for the five P-core workers and the host. Keep
  `--pool-affinity p-cores` (EXP-0021). [V]

## Code

- **The server depends on upstream setup code.** `serve` imports about 140 modules of `strata_control` and
  `strata_cli` (the installer and the launcher). They stay until Phase B. [V]
- **Python code of removed models.** The engines of Qwen3.6, Inkling 2, Hy4-Flash and Ling 3.2 are removed. Phase B1
  removed their tests, test data, mock engines and tools. Their server dialects, tokenizers and Control modules, and
  two tests whose helpers other tests import, stay until step B2. [V]
- **Picture generation in the server.** `serve/images.py` (picture generation with stable-diffusion.cpp) stays until
  step B2. Phase B1 removed the tools that built Strata's own parts into stable-diffusion.cpp (`terminal/tools/image`).
  This fork does not use picture generation. The picture reader does not use it. [V]
- **Many switches.** The engine reads about 1,555 named `STRATA_*` environment switches. Most are for other
  hardware or old experiments. [V]
- **Known test failures on Windows.** `tools/check` (`py-serve`, `py-tools`, `py-tests`) gives these failures on the
  test laptop (2026-12-06, after Phase B1). [V]
  - `py-serve`: `test_server_script_mode.py`, and a few tests that start a stand-in engine (on 2026-12-06: two
    picture-reader tests, which pass when they run alone). The test harness cannot delete a log file that the
    stand-in engine still holds open, so the count changes from run to run. Before Phase B1, the Inkling and Ling
    server tests added about 60 failures of this kind. `test_parser_long_values.py` measures time and can fail when
    the machine is busy.
  - `py-tools`: 2 failures in `test_exit_with_parent.py` (also on the tree before Phase A, `0b200c224`).
  - `py-tests`: none.
  - The full run takes about one hour (`py-serve` 17 min, `py-tools` 9 min, `py-tests` 35 min).
