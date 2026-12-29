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
- **Pictures cost RAM and speed while the reader runs.** The CPU picture reader (`vagastrata-vision.exe`) works with
  this model: 4.6 to 6.6 s for a picture when the reader must start, 1.4 s from the cache, about 300 tokens of context,
  and 0.98 GiB of RAM while it runs. While it is loaded (idle), the write speed is about 9% lower and the read speed
  about 3% lower ([EXP-0018](../research/EXP-0018-pictures-run-config.md)); with `"elastic": true` it stops after
  `elastic_idle_s` seconds without a picture (60 s in [RUN.md](RUN.md)). The GPU reader needs 1.1 GiB of VRAM, which the
  256K config does not have free ([EXP-0014](../research/EXP-0014-pictures.md)). The loaded reader's RAM comes from the
  3.5 to 5 GiB that stay free during a request ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)) [E]. [V]

## Build

- **CUDA toolkit version.** Use CUDA 13.0.x. Do not use 13.2.0 or 13.2.1: upstream reports that they make wrong
  code for sm_120, and that 13.2.2 is correct. [C] CUDA 12.9 and 13.0 also make wrong code for one pattern: a byte
  store of the bits of an FP16 value. Two kernels had it; since 2026-12-28 they use another form (upstream
  `d6712de45`). The run config of RUN.md does not run them. [V]
- **Visual Studio.** CUDA 13.0 to 13.2 accept only Visual Studio 2022 (version 17). [V]

## Memory (8 GB VRAM, 32 GB RAM)

- **Do not page-lock all experts.** The default expert arena page-locks all experts (about 16 GiB) in RAM.
  Windows refuses that on a 32 GB machine. Two modes work: the RAM copy (`--resident-experts`: a page-locked copy of
  most experts, 5 GiB of RAM free after the copy at the start), and the arena with a pin cap (`STRATA_ARENA_PIN_GIB=12`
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
  when the free commit is short ([EXP-0011](../research/EXP-0011-commit-double-charge.md)). Since 2026-12-22 it decides
  this for each piece of 1 GiB: in the starts of that day, none to two of the 11 to 15 pieces were registered. A copy
  that is registered as a whole makes the read speed 2.6% lower (4K prompt); the write speed does not change. [V]
- **The RAM copy is at most about 15 GiB, or 13.1 GiB with the KV cache in RAM.** Windows charges page-locked memory to
  a pool of shared GPU memory that all GPUs share: 18,311 MiB here, and the desktop on the integrated GPU uses about 1.4
  GiB of it. The engine sizes the copy to the pool's free part minus 1 GiB, so the copy is at most about 15.0 GiB on
  this laptop, also with all programs closed ([EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). With the KV cache
  in page-locked RAM (`--kv-resident`), the pool also holds the KV cache: the copy is then at most about 13.1 GiB at
  256K context and 14.3 GiB at 128K (2026-12-22). [V]
- **The server needs much RAM, and gives a part back.** It keeps up to 16 GiB page-locked (the RAM copy, the KV cache
  and buffers). On Windows it gives pieces of the RAM copy back when less than 3.5 GiB of RAM is free, down to 1 GiB,
  and then writes more slowly. This needs `--adapt-async 1` and `STRATA_FILE_RELEASE=1`; without them the copy keeps its
  size. The engine does not look at the free RAM while it reads a prompt (11 s for 32,000 tokens). A program that takes
  several GiB within a fraction of a second can still be faster than the engine
  ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)). [V]
- **Speed depends on free RAM.** With less free RAM, the RAM copy holds fewer experts, and the engine reads the
  rest from the SSD. Close large programs before a long session. Compare speeds only between runs with the same
  free RAM. [V]
- **The read mode of the experts outside the RAM copy.** With `--resident-experts` alone, as in the run config of
  [RUN.md](RUN.md), the engine reads them through the file cache. With a fixed size of the copy
  (`--resident-budget-gib`, as in the comparisons of [BENCHMARK.md](BENCHMARK.md)), it does that only if the free RAM
  after the copy is at least 4 GiB more than their size (3.6 GiB with the KV cache in RAM). Else it reads them directly
  from the SSD: a 4 ms slower window and a 17% slower prompt read in one run each
  ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). `STRATA_UNBUFFERED_LOAD=0` forces the file cache. The
  expert arena (above) reads no experts from the file during decode. [V]
- **The test tools need about 24 GB of free RAM at the start.** They stop the server when free RAM falls below 1.5 GiB
  (AGENTS.md rule 8). With the run config of [RUN.md](RUN.md), the lowest free RAM was 5.2 GiB with 24.5 GiB at the
  start and 3.5 GiB with 20.5 GiB ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)). The speed depends on the
  size of the RAM copy, so `vaga/bench_warm.py` waits for 24 GiB. With the KV cache in VRAM and the build of 2026-12-06,
  19.6 GiB at the start was enough for a 32K-token prompt in `vaga/server_check.py` (7 of 7 checks), and 17.0 and 17.9
  GiB were not. [V]
- **With about 20 GiB of free RAM at the start, the engine is slower.** With 20.5 GiB free at the start, the RAM copy is
  about 10 GiB, and about 2,000 of the 10,240 experts are only in the model file. Since EXP-0028 the RAM copy
  follows the use: on the warm server with a text of another kind in each request, a verify window reads about 16
  experts from the file (before: about 68). The first answer after a start and the first part of an answer to a new kind
  of text read more. The experts that the CPU pool needs at once come directly from the mapped file
  ([EXP-0027](../research/EXP-0027-same-bits-ports.md)). The engine's background reads of a layer's experts
  (`STRATA_COLD_OVERLAP=1`) are slower on Windows (write −29%): their threads read the file by page faults
  ([EXP-0024](../research/EXP-0024-lookahead-start.md)). [V]
- **The asynchronous adaptive tier needs twice the exchange buffers.** With `--adapt-async 1` and 192 swaps, the
  engine page-locks about 0.6 GiB of exchange buffers. When the RAM copy fills the shared GPU memory, the server then
  does not start (`pinned-memory-exhausted`). The run config of [RUN.md](RUN.md) sets `--adapt-swaps 96` (decision
  D-022). [V]
- **Draft layer at 256K.** With the whole int8 KV cache in VRAM at 256K, only about 1.6 GiB of VRAM is free, and the
  engine removes the draft layer. `STRATA_MTP_KEEP=1` keeps it. With the KV cache in RAM (`--kv-resident 20480`), about
  3 GiB of VRAM is free for the expert cache and the draft layer. [V]
- **The expert cache at 256K.** With the whole KV cache in VRAM, the expert cache holds about 70 of the 10,240 experts,
  and nearly all experts run on the CPU. With the KV cache in RAM (`--kv-resident 20480`), it holds about 2,000 experts
  with DFlash2 and 1,930 with the draft layer ([EXP-0030](../research/EXP-0030-dflash2.md)). 70 to 80% of the expert
  work of a written token then hits it. With `--vram-physical`, as in the run config, it holds 2,472 experts
  ([EXP-0034](../research/EXP-0034-engine-round-0.2.44.md)). [V]
- **`--vram-physical` leaves about 400 MiB of VRAM free.** When another program needs more, for example a game, Windows
  can move GPU memory to the RAM. We tested only a small CUDA program beside the engine (0.3 GiB): nothing ended. Leave
  the option out when the graphics card drives a display (decision D-030, EXP-0034). [V]
- **No KV growth at 256K.** `--kv-grow` needs every expert in RAM, and the RAM copy mode does not have that. The KV
  cache in RAM works: with `--kv-resident 20480`, the whole KV cache (2.58 GiB at 256K) is in page-locked RAM, and
  20,480 cells of each QSA layer stay in VRAM. At 24K, 94% of the KV reads hit VRAM. The output does not change
  ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Context.** At 512K context, the int8 KV cache alone needs about 5.2 GiB (10,560 bytes for each token), so it
  does not fit in 8 GB of VRAM. The `q4_0` KV cache needs about 2.8 GiB at 512K. With `--kv-resident`, the 5.2 GiB go
  to page-locked RAM, and the RAM copy is about 2.6 GiB smaller than at 256K. We did not test it. [E]

## Output

- **A drafter can change the text a little, not its quality.** With DFlash2 or the draft layer, the output is not
  bit-identical to the output without it: near-ties can change. Each token is still the choice of the main model, and
  its probabilities differ no more than between two starts of one setup ([EXP-0030](../research/EXP-0030-dflash2.md)).
  [V]
- **The answers change between requests.** In one server, the same prompt gives other probabilities in each
  request. Two adaptive parts of the engine cause it ([EXP-0010](../research/EXP-0010-quality-gate.md)):
  - the adaptive tier moves experts into the expert cache, and the GPU and the CPU compute an expert differently;
  - the draft policy chooses the verify windows from measured times;
  - the PCIe share: with a page-locked RAM copy, the GPU computes a share of the missed experts, and the engine
    measures this share in the first request ([EXP-0011](../research/EXP-0011-commit-double-charge.md)).

  With `--adapt-swaps 0`, without drafts and with a fixed `--pcie-frac`, the answers are bit-identical. Prompt reuse
  does not change them.
  With `--pcie-frac 0` (no PCIe share), eight one-shot runs of one prompt gave the same output, also with drafts and
  the adaptive tier ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). With `--adapt-async 1`, a change of
  timing can still change it: a swap round that ends one verify window later moves an expert from the CPU to the GPU
  in that window (one of 30 runs, [EXP-0025](../research/EXP-0025-read-ahead.md)). `--adapt-async 0` makes such runs
  repeat.
  The run config of [RUN.md](RUN.md) accepts this (decision [D-015](DECISIONS.md)).
  One-shot runs also differ, through the measured CPU share of prompt reading (`STRATA_PREFILL_CPU_SHARE=0` fixes
  it). llama.cpp repeats its answers exactly. [V]
- **The output depends on the code path.** Paths that should give the same numbers differ by a mean KL of about
  0.05 on the yardstick texts: the int8 KV cache against fp16, and a share of the experts on the GPU against the
  CPU. With the int8 KV cache, about one token in 15 gets another top choice, but the perplexity does not change
  significantly ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md)). The read path of a short prompt (the
  verify windows or the batched prompt path) also changes the answer. [V]
- **`--expert-cache 0` is not "off".** With an expert profile in the run config, the engine reads it as `auto`. [V]
- **Use the n-gram table.** Always give `--ple-gguf <shard 2>`. Without the n-gram table, every result changes. [V]

## Speed

- **Slow first token in a one-shot run.** A one-shot run builds the RAM copy at start (5 to 8 s on 2026-12-22).
  The server builds it one time. [V]
- **Uniform expert profile.** The expert profile is uniform, not traced from real use.
  The expert cache therefore does not know at the start which experts are used most. The adaptive tier learns them:
  with the KV cache in RAM, the hit rate rose from about 60 to 75% in the first requests of a server, and the first
  request after a start wrote about 20% slower than the later ones ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). [V]
- **Long prompts slow the write speed.** The write speed falls as the conversation gets long. [V]
- **The CPU expert rows wait for RAM latency.** The hardware prefetcher stops at each 4 KiB page. Before 2026-12-21, the
  engine requested no weights ahead by default (`STRATA_ROW_PF` was 0). The rows phase of the CPU pool then reads 27 to
  32 GB/s; with `STRATA_ROW_PF=4096`, 40 to 47 GB/s, with the same output bits. A faster pool also needs a smaller PCIe
  share: else the GPU waits for the PCIe stream ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). The run
  config of [RUN.md](RUN.md) sets it (decision D-021). Since 2026-12-21 it is also the engine's default on x86 CPUs with
  AVX2 and without AVX-512 ([EXP-0027](../research/EXP-0027-same-bits-ports.md)). [V]
- **E-cores make the CPU expert pool slower.** On Windows on this laptop, 12 E-core workers or 17 workers on all cores
  read 19 to 20 GB/s in the rows phase, against 40 GB/s for the five P-core workers and the host. Keep
  `--pool-affinity p-cores` (EXP-0021). [V]
- **The n-gram table is read from the SSD.** 256 written tokens read about 51,000 rows of the n-gram table from the
  SSD (212 MB), and the engine waits about 10% of the decode time for them
  ([EXP-0022](../research/EXP-0022-lossless-options.md)). [V]

## Code

- **No installer.** You write the run config by hand, as in [RUN.md](RUN.md) (decision D-028). The server uses 21 files
  of upstream's Control code (`terminal/strata_control`, 4,983 lines). [V]
- **Words for removed models.** A few kept files still have rules and texts for Inkling 2, Hy4-Flash and Ling 3.2.
  Examples are `speed_switches.py` and `vision_reader.py` in `terminal/strata_control`. They have no effect here. [V]
- **The chat page has no `xhigh`.** Its highest thinking level is `high`. Set `xhigh` in a request or in the run config
  ([RUN.md](RUN.md)). [V]
- **No second start for an engine that starts later.** With `--lazy`, the engine starts with the first request. When
  DFlash2 does not load then, the server tries three times with DFlash2 and answers with HTTP 503. Only a start
  together with the server is repeated without a drafter. [V]
- **A model that insists on its stop.** When a reply stops inside a tool call, the server continues it at most four
  times. Then the client gets a call without an end, and the answer names it (`strata_unread_tool_markup`). Each time,
  the engine reads the reply again: about 2 s, and up to 11 s for a long one
  ([EXP-0033](../research/EXP-0033-replies-read-again.md)). [V]
- **Old calls as raw text.** With Qwen4, a client can send an earlier tool call as text in the `content` of a reply, not
  in `tool_calls`. Then the tags are text for the model, unless the server still has the tokens of that reply. [V]
- **A client that drops the thinking fills the context faster.** The server puts the thinking of earlier replies back
  into the prompt, because the template of Qwen4 keeps it. It leaves the thinking out when the prompt fills 85% of the
  context. `STRATA_RESTORE_REASONING=0` turns this off. [V]
- **Picture generation in the server.** `serve/images.py` (picture generation with stable-diffusion.cpp) stays until
  a later step (B2 of the [roadmap](ROADMAP.md)). Phase B1 removed the tools that built Strata's own parts into
  stable-diffusion.cpp (`terminal/tools/image`). This fork does not use picture generation. The picture reader does not
  use it. [V]
- **Many switches.** The engine code reads 948 named `STRATA_*` environment switches (`tools/settings_register.py
  --names`, 2026-12-22). Most are for other hardware or old experiments. [V]
- **Python tests on Windows.** `tools/check` (`py-serve`, `py-tools`, `py-tests`) gives no failure on the test laptop
  (2026-12-28): 3,084 tests passed, and 154 were skipped. [V]
  - Most skipped tests need Linux, a tokenizer or a package that is not installed.
  - Some tests measure time: `test_parser_long_values.py`, `test_monitor.py` and `test_connection_deadline.py`. They can
    fail when other programs use the CPU. Run them again alone.
  - One after the other, the three suites take about 18 minutes [E]. In 11 parallel parts (`--shard`), they took 7
    minutes, and all programs together wrote 0.4 GB to the SSD.
