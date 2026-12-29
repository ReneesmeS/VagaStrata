# Decisions

This page records each decision about the direction of this fork, with its reason.
Add a new decision at the end. Do not change an old decision: write a new one that replaces it.

Format: number, date, decision, reason, result.

## D-001 (2026-12-04): Base the fork on Strata

- **Decision:** Base the fork on Strata ([Niko1221/Strata](https://github.com/Niko1221/Strata), MIT).
  Do not base it on PolyStrata or RustingStrata.
- **Reason:** Strata was the fastest engine for Qwen4-35B-A3B on the target laptop
  (see [EXP-0001](../research/EXP-0001-engine-comparison.md)). A C++/CUDA build of one shape takes about 5 minutes,
  and a change to one file rebuilds in about 30 seconds. The Rust engine needed 7.5 minutes for each change.
- **Result:** The fork started from upstream v0.2.25 with upstream PR #7790 (Qwen4) and PR #7835 (QSA fix).

## D-002 (2026-12-04): One model family, one backend, one machine class

- **Decision:** The fork runs the Qwen4 family (shape `q4_lite`) with CUDA on an 8 GB RTX 50 laptop.
  llama.cpp is the engine for other models and the reference for correctness.
- **Reason:** Each Strata model family is a separate engine that is made by hand for that model.
  Each backend multiplies the work for each change. We cannot test HIP, SYCL or Metal.
- **Result:** We remove the other model engines (Qwen3.6, Ling 3.2, Inkling 2, Hy4-Flash) and the HIP, SYCL and
  Metal backends. Other shapes of the Qwen4 family stay, because they are only header files.

## D-003 (2026-12-04): Keep the vision code

- **Decision:** Keep the code that reads pictures (`engine/src/image`, the picture reader in `serve`).
- **Reason:** Vision can be useful later. It can run on the CPU, which does not use VRAM.
- **Result:** Vision is not built or tested now. It is a "Later" item in the [roadmap](ROADMAP.md).

## D-004 (2026-12-04): Sync to upstream v0.2.27 and keep in-place GGUF reading

- **Decision:** Merge upstream v0.2.27 (117c554a8). Keep our code that reads the merged tensors of the GGUF in place
  (`attn_qkv_gate`, `ssm_beta_alpha`, `hc_*_down_inject`).
- **Reason:** Upstream v0.2.26 added official Qwen4 support and closed PR #7790. Upstream reads the GGUF only after
  it writes a 40-block copy of shard 1 (about 20 GB more disk for UD-IQ4_XS). The target laptop has little free disk.
- **Result:** Our own changes on top of upstream are about 550 lines in 10 files.

## D-005 (2026-12-04): Use the shape name `q4_lite`

- **Decision:** Build the shape `q4_lite`. Remove our shape `q4_35b`.
- **Reason:** The two shapes have the same values. Upstream compiles its Qwen4 speed changes (`STRATA_Q4_OPT`) and
  the Loop adapter only for the name `q4_lite` (`engine/cmake/strata_geometry.cmake`).
- **Result:** `vaga/build.cmd` builds `q4_lite` by default.

## D-006 (2026-12-04): Delete first, restructure later

- **Decision:** Phase A only deletes parts. It does not move or rename the files that stay.
  The fork stays merge-compatible with upstream until upstream's Qwen4 work slows down.
  Then Phase B restructures the code, and we take single upstream fixes by hand.
- **Reason:** Upstream changes its Qwen4 code every day. A merge is the cheapest way to get these changes.
  Moved or split files make each merge hard.
- **Result:** `vaga/sync_upstream.py` merges a new upstream release and removes what we deleted.

## D-007 (2026-12-04): Keep the full upstream history

- **Decision:** Keep the full git history of upstream in this repository.
- **Reason:** A merge needs the shared history. The history is about 150 MB.
- **Result:** If the repository becomes public, push it as a separate repository, not as a GitHub fork.

## D-008 (2026-12-04): Drop our reasoning-effort patch

- **Decision:** Remove our patch for the reasoning-effort words in `serve`.
- **Reason:** Upstream `serve/qwen4_dialect.py` maps the same words in the same way
  (`medium` to `high`, `max` to `xhigh`, `off` to thinking off).
- **Result:** The server uses upstream code for reasoning effort.

## D-009 (2026-12-04): A switch for an experiment has a time limit

- **Decision:** A new switch for an experiment (an environment variable or an option) stays for a maximum of about
  two weeks. Then make it the default, or delete it.
- **Reason:** Upstream has about 1,555 `STRATA_*` switches in the engine. Old switches make the code hard to read
  and hard to test.
- **Result:** Each experiment in [research](../research/README.md) names the switches that it adds.

## D-010 (2026-12-04): Docs in STE style, with technical facts only

- **Decision:** Write the docs in the style of [STYLE.md](STYLE.md) (ASD-STE100). Write only technical facts.
- **Reason:** Short, clear text is easy to keep correct. The repository can become public.
- **Result:** The docs of upstream are removed. A small new set replaces them.

## D-011 (2026-12-04): Serve the models of this machine, not one model

- **Decision:** The goal is the fastest inference of the models that are chosen for this machine: MoE, dense and
  looped models. Qwen4-35B-A3B is the first and current model. This decision replaces the "one model family" part
  of D-002. The single backend (CUDA) and the single machine class stay.
- **Reason:** New models come out often. A new model must be cheap to try and to compare with the current one.
- **Result:**
  - [NEW_MODEL.md](NEW_MODEL.md) gives the path for each kind of model: a new shape of a family that the engine
    has; a family that upstream has (restore it); a new architecture (llama.cpp first, a port only if measurements
    justify it).
  - The benchmark tools get llama.cpp support, so each model and each engine is measured in the same way.
  - The Phase A removals stay reversible: no path moved, and `vaga/removed.txt` lists each removed path.

## D-012 (2026-12-04): Protect the hardware

- **Decision:** Work in a way that keeps the wear on the SSD, the battery and the cooling low.
- **Reason:** The test machine is a laptop with one 512 GB SSD that is about 85% full. Writes wear an SSD; reads
  do not. A nearly full SSD wears faster. Heat and a full charge age a battery.
- **Result:** These rules (also in [AGENTS.md](../AGENTS.md)):
  - Download each model one time. Record its SHA-256 in [research/models.md](../research/models.md). Do not delete
    a model and download it again.
  - Read model files in place. Do not write a copy of a model file if another way exists.
  - Before a write of more than 1 GB, check the free disk. Keep at least 15% of the SSD free.
  - Keep enough free RAM, so that Windows does not write to the page file.
  - Use incremental builds. Run the targeted tests first. Run the full Python check (about 1 hour) only before a
    merge into `main`.
  - Keep benchmark runs short, and record the GPU temperature.

## D-013 (2026-12-04): Quality before speed

- **Decision:** Answer quality comes before speed. Do not accept a change that lowers quality to gain speed.
  A change that alters the output (expert skipping, a smaller KV format, an expert subset, a draft rule) needs a
  quality measurement with `vaga/quality_check.py` and the agreement of the person who uses the machine.
- **Reason:** The fork serves real work. A fast wrong answer has no value.
- **Result:** The open quality finding of [EXP-0010](../research/EXP-0010-quality-gate.md) is the first item of the
  roadmap. Research items that change the output (KEEP, CECAR, upstream #7676) wait until the quality gate is
  reliable.

## D-014 (2026-12-04): The yardstick is the quality check

- **Decision:** Measure each change that can alter the output with the yardstick (`vaga/yardstick.py`): the top-1
  agreement and the KL divergence against a reference run, and the perplexity, for each text and in total. Evaluate
  the numbers together with the speed gain. A KL above 0 alone is not a reason to reject a change. The person who
  uses the machine decides. This decision replaces the measurement part of D-013 (`vaga/quality_check.py`).
  The rest of D-013 stays: quality comes before speed.
- **Reason:** The gate of `vaga/quality_check.py` compares 8 greedy answers and stops at the first different token.
  It cannot show which of two paths is closer to the model ([EXP-0010](../research/EXP-0010-quality-gate.md)).
  The yardstick compares the next-token probabilities at 4,995 positions of 5 fixed texts. The perplexity shows if a
  run predicts real text worse. The KL and the top-1 agreement show how different a run is from the reference. Paths
  that should give the same numbers already differ by a mean KL of about 0.05, so "KL = 0" is not a useful rule.
- **Result:**
  - AGENTS.md rule 12 names the yardstick. [BENCHMARK.md](BENCHMARK.md) gives the reference numbers to compare with.
  - The rule for the trade-off between quality and speed is open. It comes when more changes are measured.
  - `vaga/quality_check.py` stays as a check of the server path: the chat template, the prompt token counts and the
    answers.
  - The research items that wait for a reliable quality check (D-013) can now be measured.

## D-015 (2026-12-04): Keep the adaptive parts of the run config

- **Decision:** Keep the adaptive tier and the measured window costs of the draft policy in the run config.
  Accept that the same request can give a different answer each time.
- **Reason:** The causes of the changing answers are known and are not faults
  ([EXP-0010](../research/EXP-0010-quality-gate.md)): the adaptive tier changes which experts the GPU computes, and
  the draft policy changes the verify windows. The yardstick showed no clear loss of quality when part of the experts
  run on the GPU: the perplexity changed in both directions on single texts. Without the adaptive tier, the hit rate
  of the expert cache fell from about 45% to 4% (EXP-0010, part 3).
- **Result:** A test that needs repeatable answers uses `--adapt-swaps 0` and no drafts (`--suffix-draft 0`, no
  `--mtp`), or the fixed setup of the yardstick. The answers of the server are not a check between builds.

## D-016 (2026-12-04): Run the checks that match the change

- **Decision:** Run the checks for the code that changed. Run the full Python check (about 1 hour) only after an
  upstream sync. This decision replaces the part of D-012 that runs the full Python check before each merge into
  `main`.

  | What changed | What to run |
  |---|---|
  | `docs/`, `research/`, `vaga/` | `tools/check_links.py` (a few seconds), and one run of a changed tool |
  | the engine (C++) | the build, then AGENTS.md rule 5: the benchmark and, if the output can change, the yardstick |
  | `terminal/serve` | `py-serve` and `vaga/server_check.py` |
  | a tool in `terminal/tools` | the test files of that tool |
  | an upstream sync | the full Python check, one time |

- **Reason:** The three Python suites test only `terminal/` and `tools/`. None of them tests `vaga/`, the docs or the
  C++ engine. Of the 349 files of `py-tests`, 24 import the server; the others test the installer, the launcher and
  the CLI. In `py-serve`, 34 of 224 files test removed model families. A full run for a change that it cannot test
  costs an hour of CPU time and heat and gives no information (D-012).
- **Result:** AGENTS.md rules 5 and 11 point to this table. Phase B removes most of the unused tests.

## D-017 (2026-12-05): The picture reader is `terminal/tools/vision`, not `engine/src/image`

- **Decision:** Keep the picture reader `strata-vision` (`terminal/tools/vision`, Strata's own Qwen vision tower) and
  the server's picture path. `engine/src/image` is not a picture reader: it is a test program for picture generation
  (`strata-image`, Qwen-Image 2.1) that no build and no server uses. Remove it in the next deletion pass. This
  decision replaces D-003.
- **Reason:** D-003 kept `engine/src/image` as "the code that reads pictures". Its own header says otherwise. The real
  reader works with this model on this laptop ([EXP-0014](../research/EXP-0014-pictures.md)).
- **Result:** `vaga\build_vision.cmd` builds the reader. Pictures enter the run config after the sync to upstream
  v0.2.28, which adds picture support for the `q4_lite` engine.

## D-018 (2026-12-05): Port useful upstream commits; do not merge releases

- **Decision:** Do not merge upstream releases any more. Review each release, and port the single commits that help
  here with `git cherry-pick -x`: commits that change code that we compile or run (the general engine, the server and
  the tools that we use). Keep a port only when it is measured to help (decisions D-013 and D-014). If upstream
  solves a problem that we solved in another way (for example #8207 against
  [EXP-0011](../research/EXP-0011-commit-double-charge.md)), measure both and keep the better one. Record each
  reviewed commit in [research/upstream.md](../research/upstream.md). This decision replaces D-006 and the
  `vaga/removed.txt` part of D-011.
- **Reason:**
  - Upstream's Qwen4 work moved to a separate engine (`strata-q4-lite`, `engine/src/q4lite`). It reads only
    upstream's own `.strata` files, and our build does not compile it.
  - A merge of v0.2.28 adds 93 files and 29,467 lines to our tree. About 170 of these lines change code that we
    compile. 7 of its 151 commits help here. A fork that merges grows with upstream; this fork must stay small and
    clear.
- **Result:**
  - Phase B starts now ([ROADMAP.md](ROADMAP.md), steps B1 to B5): there is no merge to keep possible. Keep the paths
    of the upstream files that we compile, so that later commits apply to them. Delete what we do not compile or run.
  - `vaga/sync_upstream.py` and `vaga/removed.txt` are not used any more; step B1 deletes them. The git history
    keeps every removed part.
  - [UPSTREAM.md](UPSTREAM.md) gives the procedure. AGENTS.md rule 4 changes.
  - The full Python check of D-016 runs after a change to many Python parts (a port of many server commits, or a
    Phase B step that removes Python code), not after a sync.
  - Pictures enter the run config after the port of the server's reader commit of v0.2.28, not after a sync (this
    changes the result of D-017).
  - Costs: each port takes some work by hand, and an upstream improvement arrives only when we review and port it.

## D-019 (2026-12-06): The fork's name is VagaStrata

- **Decision:** Rename the fork from StrixStrata to VagaStrata in everything that the fork owns: the documents, the
  programs (`vagastrata.exe`, `vagastrata-vision.exe`), the tools folder (`vaga/`), the build folders
  (`build/vaga-*`), the build settings (`VAGA_CUDA`, `VAGA_JOBS`) and the API model name
  (`qwen4-35b-a3b-vaga`). Keep upstream's internal names (the `STRATA_*` switches, the CMake targets, the Python
  packages), and keep the measured data as they were recorded.
- **Reason:** The fork becomes a public repository with its own name. Upstream's internal names stay, so that
  upstream commits still apply (D-018).
- **Result:** Version 2026.12.4 is the last one under the old name. Rows of `research/data` keep the old program and
  label names.

## D-020 (2026-12-08): The run config keeps the KV cache in page-locked RAM

- **Decision:** The 256K run config of [RUN.md](RUN.md) keeps the KV cache in page-locked RAM (`--kv-resident 20480`, with
  `STRATA_FILE_RELEASE=1`). Accept that the server keeps about 2.9 GiB less RAM free during a request.
- **Reason:** With the whole int8 KV cache in VRAM, the expert cache holds 67 experts at 256K. With the KV cache in
  RAM, it holds about 1,610, the server writes 13.8% faster and reads 33 to 68% faster, and the output for the KV
  cache does not change ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). A larger RAM headroom does not give back
  the free RAM and costs the write gain.
- **Result:** docs/RUN.md uses it, with the draft layer of 2026-12-07 and `--spec 3`
  ([EXP-0020](../research/EXP-0020-draft-layer-1207.md)). The test tools need about 24 GB of free RAM at the start
  (AGENTS.md rule 8). The engine work that keeps more RAM free is in the [roadmap](ROADMAP.md).

## D-021 (2026-12-09): The run config requests the CPU expert rows ahead

- **Decision:** The run config of [RUN.md](RUN.md) sets `STRATA_ROW_PF=4096`: the row loops of the CPU expert pool
  request the weights 4 KiB ahead of the row that they compute, into L2.
- **Reason:** Without it, the rows of the CPU experts wait for RAM latency, because the hardware prefetcher stops at
  each 4 KiB page. The rows phase then reads 27 to 32 GB/s; with the prefetch, 40 to 47 GB/s, with the same output bits
  ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). On a warm server with the PCIe share of the start, the
  write speed was +1.4% and the read speed +0.7% (within the noise): the GPU then waits for the PCIe stream.
- **Result:** docs/RUN.md uses it. The larger gain needs a smaller PCIe share, and the engine default for CPUs without
  AVX-512 is to come; both are in the [roadmap](ROADMAP.md).

## D-022 (2026-12-15): The run config uses the asynchronous adaptive tier

- **Decision:** The run config of [RUN.md](RUN.md) sets `--adapt-async 1 --adapt-swaps 96`: the adaptive tier swaps
  experts into the expert cache between the verify windows, at most 96 in each round.
- **Reason:** On the warm server at 256K, the write speed was +7.0% with 192 swaps (2026-12-13) and +7.5% with 96
  swaps (2026-12-15), and the read speed did not change ([EXP-0022](../research/EXP-0022-lossless-options.md)). The
  arithmetic does not change: only the time of the swaps changes. The asynchronous tier needs two exchange buffers for
  each swap. With 192 swaps, the engine page-locks about 0.6 GiB of them; when the RAM copy fills the shared GPU
  memory, the next page-locked allocation fails, and the server does not start (`pinned-memory-exhausted`). 96 swaps
  need the page-locked memory of the blocking tier's 192 swaps.
- **Result:** docs/RUN.md uses both options. The answers are not bit-exact from run to run, as with the adaptive
  tier (decision D-015).

## D-023 (2026-12-21): The CPU tests of the engine are part of the checks

- **Decision:** After a change of the CPU kernels, the quantization layer, the CPU pool or a CMake file, also run
  `vaga\test_cpu.cmd` (about 3 minutes). This adds a row to the table of D-016. `engine/third_party/strata-ggml` stays,
  because it is the reference of these tests.
- **Reason:** The Python suites and the build do not test the C++ code. The CPU tests compare the kernels with ggml bit
  for bit, and they need no GPU and no download. The next steps of the roadmap change these kernels.
- **Result:** 195 tests: 185 passed, 10 skipped on 2026-12-21. `pool_test` and `expert_parity` need a model pack and are
  skipped; other tests of the pool run.

## D-024 (2026-12-21): Two engine defaults for this machine class

- **Decision:** On Windows, the CPU pool reads the experts outside the RAM copy from the mapped GGUF, without a copy
  (`STRATA_COLD_OVERLAP` 4). On x86 CPUs with AVX2 and without AVX-512, the row prefetch is 4096 bytes when
  `STRATA_ROW_PF` is not set. The second part extends D-021 from the run config to the engine.
- **Reason:** Both keep the output bits, and both are measured on this machine class
  ([EXP-0027](../research/EXP-0027-same-bits-ports.md), [EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)).
- **Result:** `STRATA_COLD_OVERLAP=0` and `STRATA_ROW_PF=0` give the old behaviour.

## D-025 (2026-12-22): The RAM copy follows the use and the free RAM

- **Decision:** With `--resident-experts`, the engine chooses the experts of the RAM copy while it runs, and on Windows
  it gives parts of the copy back when other programs need RAM. Both work without a switch.
- **Reason:** With about 20 GiB of free RAM at the start, the server writes 16% faster and reads 2.6 times as fast,
  together with the dense matrices in blocks ([EXP-0028](../research/EXP-0028-ram-copy-follows-the-use.md),
  [EXP-0029](../research/EXP-0029-dense-blocks.md)). On a laptop, other programs run beside the server: the engine must
  not cause writes to the page file ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)).
- **Result:** The output can change as it does with another amount of free RAM (decision D-015).

## D-026 (2026-12-22): DFlash2 is the drafter of the run config

- **Decision:** The run config uses the DFlash2 drafter with `--draft-conf 0.7` in place of the model's draft layer.
- **Reason:** It writes about 6% faster on the same words, more on code and JSON, and it takes less VRAM. It has no loss
  of quality: the main model picks each token, and its probabilities differ from those without a drafter no more than
  between two starts of one setup ([EXP-0030](../research/EXP-0030-dflash2.md)).
- **Result:** docs/RUN.md has it as the main way and the draft layer as the other one. Its file is a separate download
  of 0.79 GB.

## D-027 (2026-12-26): The server uses the run config as it is written

- **Decision:** The server does not find, choose or tune engine options any more. The run config names the engine
  program, the drafter and each option ([RUN.md](RUN.md)). The server adds options for other keys of the run config,
  for example `vision` or `parallel`. It also completes two options: `--conversation-cache-mib` above 0 gets
  `--conversation-cache-min-tokens 1024`, and `--loop-adapter` gets `--loop-cd-think-ids`. On a small card, it makes
  the KV window in VRAM smaller for Qwen3.8-Flash-Next only. When a start with DFlash2 fails, the server starts once
  more without a drafter. With the draft layer, it does so only when the card is short of memory.
- **Reason:** Upstream's server looks for the engines, the drafters and the tunings of upstream's installer. This fork
  does not use the installer, and for the run config of RUN.md this code changed nothing. Through it, the server could
  import 147 files (82,643 lines) of the installer and the launcher. The server code for Ling 3.2, Hy4-Flash and
  Inkling 2 could not run, because their engines are removed (decision D-002).
- **Result:** The server uses 21 small files of `strata_control` (4,983 lines). They stay at upstream's paths, so that
  upstream commits apply to them (decision D-018). The test `terminal/serve/test_server_reach.py` fails when a port
  brings another file back. The rest of the installer and the launcher can go (step B2 of the
  [roadmap](ROADMAP.md)). [NEW_MODEL.md](NEW_MODEL.md) tells how a model family comes back.

## D-028 (2026-12-27): This fork has no installer and no launcher

- **Decision:** We removed upstream's installer, its launcher and the Control code that the server does not use. Their
  tests and data went too, with the tools that nothing here needs and llama.cpp's Python package for GGUF files. The
  run config of [RUN.md](RUN.md) starts the server.
- **What stays:** The 21 Control files of the server (decision D-027). A tool that writes a file for our engine and
  model or reads its output, also when no script calls it. A test of a file that stays, at upstream's path (decision
  D-018).
- **Reason:** After decision D-027, nothing in this fork ran this code. It was 168,000 of 272,000 lines of our Python
  code, and its tests took three quarters of the test time.
- **Result:** The repository has 1,833 files; before, it had 2,583. To bring a file back, take it from version
  2026.12.8 of this fork or from upstream v0.2.27.

## D-029 (2026-12-28): A prompt repeats a reply as the model wrote it

- **Decision:** In the turns of the assistant, the server uses what the model wrote, not the form that the template or
  the tokenizer gives it. This holds for the tokens, the white space beside a tag, the spelling and the order of tool
  arguments, and the thinking that a client drops. The server never changes the text of the system, the user or a tool.
  When a client changes a reply, the changed text counts.
- **Reason:** The state of the Gated DeltaNet layers cannot go back to a place inside a reply. One other token there
  makes the engine read the whole reply again: 2 s on average, and up to 11 s
  ([EXP-0033](../research/EXP-0033-replies-read-again.md)). Checkpoints inside a reply would cost memory and time in
  each reply, and they would only make the read shorter.
  The same holds for reading a reply: Qwen4 marks its real calls with control tokens, so these tokens decide where a call
  begins and ends, not the text between them.
- **Result:** `terminal/serve/held_tokens.py` keeps the tokens. `OutputParser.feed_tag` reads the calls. `WrittenCalls`
  and `_restore_reasoning` keep the tool arguments and the thinking. Each has a switch that turns it off
  (`STRATA_REPLY_TOKENS`, `STRATA_CALL_TAGS`, `STRATA_TOOL_ARGS_AS_WRITTEN`, `STRATA_RESTORE_REASONING`).

## D-030 (2026-12-28): The run config uses the free VRAM of the card and copy windows of 12 tokens

- **Decision:** The run config of [RUN.md](RUN.md) has `--vram-physical` and `--lookup-max-t 12`. In the engine, both stay
  off by default.
- **Reason:** The display of the test laptop is on the integrated GPU, so Windows holds back about 760 MiB of VRAM for
  nothing. With the option, the engine writes 5.4% and reads 4.5% faster. With 18 GiB of free RAM at the start, both
  options together give +10% and +16%. The output keeps its quality: more experts are on the GPU, and the main model
  checks each copied token ([EXP-0034](../research/EXP-0034-engine-round-0.2.44.md)).
- **Result:** About 400 MiB of VRAM stay free. Leave `--vram-physical` out when the card drives a display or when a game
  runs beside the engine. The time limit of decision D-009 does not apply to these two switches any more.
