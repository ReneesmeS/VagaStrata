# Upstream watch

This page records the state of upstream and the upstream work that we watch.
We do not merge upstream releases any more; we port the commits that help here (decision D-018).
The procedure for a review and a port is in [docs/UPSTREAM.md](../docs/UPSTREAM.md).

## Upstream state

| Item | Value |
|---|---|
| Upstream | [Niko1221/Strata](https://github.com/Niko1221/Strata), MIT |
| Last merge | v0.2.27 (commit 117c554a8, released 2026-12-04), merged in d7f8ddda2. The last merge (D-018). |
| Newest release | v0.2.29 (commit 3f72fa282, 2026-12-08), reviewed on 2026-12-08 (below) |
| Reviewed up to | `3c18849d1` (upstream `main`, 2026-12-08), reviewed on 2026-12-09 (below) |
| Engine version of the last merge | 0.1.74 |
| Our changes on top | About 570 lines of code in 11 files, plus the Phase A removals (below) |

## Review of v0.2.28 (2026-12-05)

The seven "port" commits are in 2026.12.3 ([EXP-0015](EXP-0015-ports-0.2.28.md)).

v0.2.28 has 151 commits in the parts that we keep. 9 of them change engine code that we compile, and 8 change the
server. The others change code that we do not compile or run: upstream's `.strata` engine (`engine/src/q4lite`), the
installer, the app and their tests.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `cc169b5ea` | prefill: Qwen4 UD-Q4_K_XL experts on the fused tensor-core kernels; a 150+ SM sm_120 tile line | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | The base of `f0193c5da`. |
| `b1808a0f4` | prefill: Q6_K gate/up with Q6_K down on the fused tensor-core kernels | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | `f0193c5da` needs it (the same file). |
| `f0193c5da` | prefill: UD-IQ4_XS on the fused tensor-core kernels (`STRATA_PF_FUSED_KQD`) | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | The file type of our model: prompt reading. |
| `0f5334576` | prefill: `STRATA_PF_FUSED_KQD` on by default for compute capability 12.0, 8.9 and 8.6 | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | The default for our GPU type. |
| `ba384c847` | gguf hc down: `STRATA_GR_DOWN_RPW` rows per warp | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | The GGUF write path. Measure it. |
| `9f7f0a994` | gguf: hc down with 1 row per warp at T=1 by default; `STRATA_HC_PERSIST=1` start fix | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | The GGUF write path at T=1. Measure it. |
| `c0120dde4` | decode: 16-warp expert kernels for K-quant and Q8_0 experts (`STRATA_GU_NT512`) | try | Our down projections are Q4_K, but only the experts in the expert cache use these kernels. |
| `2bdd134a2` | serve: a Qwen4 GGUF run starts with a bare `--vision` and keeps its picture reader | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | Pictures in the run config ([EXP-0014](EXP-0014-pictures.md)). |
| `8104ebcb2` | generate: the n-gram table's residency counts only the experts that the card does not hold | reject | Linux and HIP only. |
| `b31220194` | release stamp 0.2.28 | reject | Version numbers of the app. |
| `7132dafee` | Qwen4: a start never gives the engine a prepared file that is not on the disk | reject | Launcher logic; our run configs are written by hand. |
| `9fba4053a`, `ef12a9cfc`, `65e6b47da`, `fcffc7388`, `de888c46a`, `5d8593876` | the app, the Mac, the `.strata` engine and their tests | reject | Not used here. |

## Review after v0.2.28 (2026-12-06)

Upstream `main` has 60 commits after v0.2.28, up to `209be8e61`. 19 of them change the parts that we keep. Most of
them are installer, app and `.strata` engine work. 3 can help here.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `f9f5e3599` | serve: "Read pictures off" means no reader; the reader comes from the engine in use; a reader that cannot start never stops the engine | ported ([EXP-0018](EXP-0018-pictures-run-config.md)) | Pictures in the run config: a fault of the reader must not stop the engine. Tested: HTTP 503 for the picture, text still works. |
| `ab98cf3af` | tests: two follow-ups to the picture gate | ported ([EXP-0018](EXP-0018-pictures-run-config.md)) | Tests of the same picture path. Its change to `test_qwen4_vision_features.py` (upstream's `.strata` picture work, not in our tree) is left out. |
| `de8d8c508` | q4lite and spec: opt-in drafts for structured output; on the GGUF path, the suffix drafter | try | Can make JSON, tables and tool calls faster. It is opt-in, so the default output does not change. Its `engine/src/q4lite` part does not apply (Phase B1). |
| `162e5e90c` | qsa_prompt_attn: the Volta (sm_70) kernel body only in the sm_70 image | port (small) | Upstream compared the machine code: the sm_120 kernels do not change. Our binary loses the unused Volta kernel bodies. |
| `4d6733f90`, `ca4837d95`, `36743a2c6`, `c41053f02` | serve: the `thinking` and effort keys of a run config | reject | Our run configs do not set these keys. A later port in `serve/qwen4_kind.py` can need them as context. |
| `643dd5419`, `4d2338ae0`, `07e17e759`, `8146b8298`, `6bad54c29`, `5ff2acdc5` | the `.strata` tiers and `strata-q4-lite`: pictures, drafts, sm_70 | reject | Not in our tree (Phase B1). |
| `e1fa6a33b`, `8acaae625`, `f851376fc`, `b75e3b57a`, `ed0aa3f11` | Control, the installer and the CLI | reject | Not used here. |

## Review of v0.2.29 (2026-12-08)

v0.2.29 is upstream `main` (`3f72fa282`). It has 343 commits after `209be8e61`. 193 of them change the parts that we
keep, and 174 change files that our tree has. Most of them are AMD (Strix Halo, RDNA), Mac, SYCL, app and installer
work.

The largest part is pull request #8211 by zacharyblasczyk, RubenTorney and cobra91: 106 commits of CUDA work (prompt
reading, the DFlash2 drafter, verify windows of up to 64 tokens, batch slots, IQ1 and IQ2 experts). It holds #7812,
#7813, #7861, #7879, #7916, #7951 and #8017 of our watch list. Upstream merged it in `67f6e846f`. Then upstream made
each of its parts opt-in (`be0c00879`): with no switch set, each card takes the path of engine 0.1.75.1.
`STRATA_NV8211=1` turns the parts on for each NVIDIA card. `STRATA_SM120_PERF=1` turns them on for the measured
desktop cards (RTX PRO 6000, 5090, 5080), and `STRATA_SM120_UNMEASURED=1` adds the other 12.0 cards, as this laptop.
Upstream measured the parts with all experts in VRAM [C]. The GPU kernel ports of v0.2.28 gave a few percent here
([EXP-0015](EXP-0015-ports-0.2.28.md)). Thus a port of the whole bundle waits. A single part can come with its
measurement.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `0645bcfe1` | Qwen's draft layer of 2026-12-07 for the GGUF builds | used ([EXP-0020](EXP-0020-draft-layer-1207.md)) | We take the new draft layer from Unsloth's updated shard 1, not through upstream's installer. |
| `d6712de45` | ptxas makes wrong code for two byte stores of a Q8_0 scale (`F2I.U8.F16`) | port (small) | CUDA 12.9 and 13.0 are affected, and our tree has both places. They run only for a kept bf16 row (`--keep-canonical`, a layer split) and in the opt-in CPU-order path. The run config of docs/RUN.md does not use them [V]. |
| `44ec2414d` | the sm_86 hang, the T=1 FMA drift of the hyper-connection kernels, the fill without a profile | watch | `7baaabbb1` takes the sum-of-squares part back for the default kernel, to keep the output of 0.1.75.1. The `rsqrtf` part also changes the output: it needs the yardstick. |
| `eae0e2f63` | n-gram table: no `madvise` and no mutex for each row in the small-batch RAM gather | try | The n-gram table read at T=1. It applies to our tree. |
| `188b6b1f0` | n-gram table: the read-ahead hints only for a locked table (#7930) | try | The n-gram table read. It applies to our tree. |
| `1a8001cf7`, `7904b010e` | engine serve: a STOP right after a GEN line is not lost (#8275) | port | A fault of the server protocol. |
| `2e2190a2e` | engine: a borrow whose donor is gone reads the prompt plainly (#7699) | port | A cache miss must not stop the engine. |
| `a16119dac` | serve: a code fence right after `</think>` ends the thinking | port | Upstream measured empty answers with GSQ-RCO IQ3_XXS. Our server uses the same parser. |
| `61aa7b809` | the draft layer at one stream: fused cluster pick and select (part of #8211) | try | The draft layer is on our critical path. Measure it here. |
| `0bf690c8b` | serve: a prefix that the chat template does not render alone | reject | Only the Strata app sends `strata_prefix`. |
| `97ef5ded8` | Qwen4 on Windows: keep VRAM and RAM free for the system (#8413) | reject | Launcher logic. Our run configs are written by hand. |
| `e5e06725c` | DirectFile: open a path in the ANSI code page on Windows (#8132) | reject | Our paths are ASCII. |
| `be5cfe651`, `aa611eaf7` | #7919 and its revert | reject | Together they change nothing. |
| `8c9f9c0cf`, `d706f598a` | sm_120: a bit-plane output head behind the build option `STRATA_BW_Q4_BUILD` (off) | watch | No measurement on a laptop. |
| `61c21fece`, `718e439e4` and others | the DFlash2 drafter for Qwen4 on CUDA | watch | It needs a drafter file of 0.8 GB and a large port. Two 8 GB laptops report 57 to 110 tok/s with it, on Linux and WSL2 [C]. |
| `10fdb5b7d`, `a46d0d133`, `e9ac43b33`, `822a1feac` | IQ1_S, IQ1_M and IQ2 experts on CUDA | watch | Only for the GSQ-RCO files and other IQ1 or IQ2 files. |
| The others | Strix Halo, RDNA, HIP, Metal, SYCL, the app, the installer, Control | reject | Not used here. |

Our changes on top of upstream:

| File | Why |
|---|---|
| `engine/include/strata/core/family_layout.hpp` | The tensor layout of the merged GGUF tensors |
| `engine/src/core/native_dense.cpp` | Serve the merged tensors as row ranges, with no copy |
| `engine/src/core/expert_source.cpp` | Windows: when the free commit is short, register the RAM copy after the allocation instead of a `cudaHostAlloc` that can keep its commit charge ([EXP-0011](EXP-0011-commit-double-charge.md)). If upstream takes #8207 (closed for housekeeping on 2026-12-08), measure both and keep the better one (D-018). The #3725 cut of the RAM copy to the shared GPU memory works with one GPU too, also for the whole copy, and it uses the pool that all GPUs share ([EXP-0017](EXP-0017-shared-gpu-memory.md)). |
| `engine/src/platform/memory.cpp`, `engine/include/strata/platform/memory.hpp` | `gpu_shared_memory_pool()`: the size of the shared GPU memory pool (DXGI) and its use by all adapters (the PDH counters) ([EXP-0017](EXP-0017-shared-gpu-memory.md)) |
| `engine/src/prefill/pf_cover_test.cu` | Test shapes for 16 heads |
| `terminal/tools/iq_pack.py` | Pack a GGUF with merged tensors in place |
| `terminal/tools/mtp_rt_q4.py` | Make the draft layer (281 MB) from the GGUF |
| `terminal/tools/make_profile.py` | `--n-layer` and `--n-expert` for a 40 x 256 profile |
| `terminal/tools/q4geo_synth.py` | Small fix for the shape tool |
| `terminal/tools/test_qwen4_intake.py` | Compares the layout with the merged tensor names; checks the CUDA lists only |
| `engine/CMakeLists.txt`, `engine/cmake/strata_gpu_engine.cmake` | Without the SYCL option, the other model engines and their tests (Phase A3 and A4) |
| About 30 test files | Classes or methods that tested removed parts are gone (Phase A) |
| `.gitattributes`, `tools/no_ggml_allowlist.txt` | Without the lines that named removed files (Phase B1) |
| Removed paths | Phase A ([changelog](../CHANGELOG.md), 2026.12.1) and Phase B1 (changelog, Unreleased). The git history keeps them. |
| `vaga/*`, `docs/*`, `research/*`, `README.md`, `AGENTS.md`, `CHANGELOG.md` | Our own files |

## Review after v0.2.29 (2026-12-09)

Upstream `main` has 21 commits after v0.2.29, up to `3c18849d1`. All of them are Intel Arc, SYCL, Control, packaging and
telemetry work. None changes code that we compile or run.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `2c9898676`, `e3e624859`, `acb061421`, `891d9bfde`, `ef30701b3`, `d0974216d`, `eccbb7f24`, `1b11ee7b2`, `3bb88a5ae`, `91b7f1adb` | Intel Arc: the SYCL engine update 0.1.78, the Auto drafter rule, the `.strata` tiers | reject | SYCL and Intel Arc only. The `server.py` part of `e3e624859` runs only for the SYCL backend. |
| `4e6fd4ad3` | tools: `qwen4_mtp_patch.py` for the draft layer of 2026-12-07 | reject | We took the draft layer from Unsloth's shard 1 ([EXP-0020](EXP-0020-draft-layer-1207.md)). `e3e624859` removes the tool again. |
| `b2efe8825`, `2da6177dd`, `e657550b2`, `3c17965b4`, `1d604a3e2`, `dbbf3469e`, `969fdaa19`, `48db640eb`, `18d5ac66f`, `3c18849d1` | telemetry, the SYCL packages and their tests | reject | Not used here. |

- On 2026-12-08, upstream closed six pull requests of the watch list "for tracker housekeeping", because they conflict
  with v0.2.29: #8207, #8693, #8456, #7786, #8285 and #7676. Upstream says that this is not a rejection: an author can
  rebase and reopen. The code stays available (`git fetch upstream pull/<number>/head`).
- A benchmark on the same GPU (#8953: RTX 5060 Laptop 8 GB, i7-13645HX, DDR5-4800, Windows 11, UD-IQ4_XS, upstream
  engine 0.1.77, 256K): write 100 to 113 tok/s with answers of 512 tokens with thinking (temperature 1.0), read about
  1,875 tok/s with a 4K prompt [C]. Its settings: the DFlash2 drafter with `--spec 8`, a `q4_0` KV cache in RAM, 2,120
  expert slots divided among the layers (`--expert-cache-per-layer`), `--pcie-frac 0.25`, five pool workers on the P-cores, and upstream's 20 GB trunk
  copy of shard 1. Its log shows 75 to 77% cache hits and about 2% of the experts over PCIe, about 24.5 ms for each
  window and about 2.65 tokens for each window. Our run config wrote 61.7 tok/s with answers of 128 tokens without
  thinking (greedy) and read 1,545 tok/s ([EXP-0020](EXP-0020-draft-layer-1207.md)): about 34 ms for each window and
  about 2.1 tokens for each window [E]. The texts differ; this comparison is not measured here.

## Upstream pace (2026-12-04)

- 314 pull requests opened in 7 days, 28 merged. 850 open, 667 of them for the engine.
- 78 open pull requests name Qwen4. 18 of them name sm_120, a laptop, RAM, the CPU, the expert cache, the n-gram
  table or Windows in the title.
- Most speed pull requests are measured on an RTX 5090 with all experts in VRAM and batches of 32 to 64 tokens.
  Our limit is different (experts in RAM, batch 1). Test each one here before you take it.

## Watch list

Status: `watch`, `try`, `ported`, `rejected`, `superseded`.

| Pull request | Subject | Upstream state | Our status | Reason |
|---|---|---|---|---|
| #7790 | Qwen4-35B-A3B support (cdhcrs) | closed, not merged | ported | Our in-place GGUF reading comes from it. |
| #7774 | Qwen4-35B-A3B support | closed, not merged | superseded | Upstream wrote its own Qwen4 engine. |
| #7835 | QSA kernels follow the compiled shape | open (draft) | superseded | Upstream commit c1b6a2cb8 fixes the same fault. |
| #8207 | Page-lock the RAM experts in 1 GiB pieces (Windows refuses one large `cudaHostAlloc`) | closed 2026-12-08 (housekeeping) | watch | The problem of [EXP-0011](EXP-0011-commit-double-charge.md). Driver-allocated pieces can keep the read speed that our registration costs (2.6%). |
| #8693 | Qwen4 on 8 GB GPUs: AVX2 scales in registers, work stealing with L3 prefetch on P- and E-cores, reuse of prefetched n-gram rows | closed 2026-12-08 (housekeeping) | try | The CPU expert path of an RTX 4070 Laptop 8 GB with an i9-13900H: write +21% [C]. Its useful part for our tree is the scales in registers of `dot_avx2.cpp` (same bits); our tree has the task claims and the L3 prefetch ([papers.md](papers.md)). |
| #8456 | Windows: read the n-gram table through the OS file cache | closed 2026-12-08 (housekeeping) | try | 20.9 times less n-gram I/O for a 2K prompt (Xbox Ally X, BitLocker) [C]. Output the same. |
| #8953 | Benchmark: RTX 5060 Laptop 8 GB (our GPU), UD-IQ4_XS, engine 0.1.77, DFlash2, 128K to 1M | open | reference | 256K: write 100 to 113 tok/s, read about 1,875 tok/s with a 4K prompt [C] (see the review of 2026-12-09 above). |
| #8981 | Benchmark: RTX 5070 Laptop 8 GB, WSL2, UD-IQ4_XS, engine 0.1.77, 32K to 512K | open | reference | 93 tok/s at 262K [C]. A 4-bit KV cache beat `int8` at 262K (92.6 against 60.6 tok/s) with the same needle results [C]. Its E-core-only pool does not help on Windows here ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)). |
| #8805 | Benchmark: RTX 3090, engine 0.1.77: the draft layer of 2026-12-07 against DFlash2 | open | reference | With all experts in VRAM, the draft layer wins on prose and on code without thinking, DFlash2 on code with thinking [C]. |
| #8558 | Benchmark: RTX 5070 Laptop 8 GB, Windows 11, upstream 0.2.28, 64K context | open | reference | Write 23.5 tok/s (chat), read 1,240 tok/s (4K prompt) [C]. The engine kept 6.28 GiB of experts in RAM. |
| #7812 | Batched 256/8 router on CUDA | closed, in upstream `main` as an opt-in part of #8211 | watch | Saves time in each verify window when CPU experts are the limit. |
| #7786 | Draft layer with IQ4_NL experts | closed 2026-12-08 (housekeeping) | try | Can raise the draft acceptance. Its tool (`terminal/tools/qwen4_mtp_rt.py`) is in upstream `main` as `1810de1e4` and in our tree since v0.2.27. |
| #7916 | +0.7 to 2.3% `q4_lite` sm_120 write speed | closed, part of #8211 (opt-in) | used as switches | The defaults part (`STRATA_GRAPH_PRIO=1`, `STRATA_LFUSE_PAIR=0`) is in our build as switches: bit-exact, not slower ([EXP-0013](EXP-0013-upstream-switches.md)). The T=1..8 router kernel is not ported. |
| #8017 | `STRATA_DF_PLE=1` default on sm_120 (CUDA 13) | closed, part of #8211 (opt-in) | used as a switch | In our build: bit-exact, not slower (EXP-0013). |
| #7951 | Bit-exact Q8 hyper-connection kernels, +1.3 to 1.9% | closed, part of #8211 (opt-in) | watch | GPU work per layer is on our critical path: about 13 ms of each 3-token window are GPU work outside the experts ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)). |
| #7676 | Cap new CPU experts for each draft row | closed 2026-12-08 (housekeeping; its author ports it again) | watch | Same limit as ours, but it changes the output. |
| #7878 | cuBLAS BF16 for the n-gram table and the router | closed, moved to issue #8454 | watch | Measured at batches of 16 or more. |
| #7879 | QSA write attention, 64 slots in one launch | closed, part of #8211 (opt-in) | watch | Gains at batch 64, not at batch 1. |
| #7841, #7838, #7834 | GDN, dense INT8 and HC kernel changes | closed | superseded | Parts of #8211 replace them. |
| #7927, #7810 | DFlash2 drafter for Qwen4 | closed, part of #8211 (opt-in) | watch | Another drafter (0.8 GB file). Compare it with the draft layer of 2026-12-07 later. |
| #8285 | Elastic KV pools for the draft layer in `strata-q4-lite`: up to 496 MiB less VRAM at 256K | closed 2026-12-08 (housekeeping) | watch | For upstream's `.strata` engine. With the KV cache in RAM ([EXP-0019](EXP-0019-kv-in-ram.md)), the draft layer here takes 324 MiB of VRAM. |
| #7896 | IQ2 formats for `q4_lite` on CUDA | closed, part of #8211 | watch | Only for IQ2 quants. |
| #4039 | Smaller prompt scratch for larger `--prefill auto` chunks | open | rejected | Its main part does nothing with the fused prompt experts of our file. |
| #7813 | MXFP8 MoE prompt reading for K-quants | closed, part of #8211 (opt-in) | rejected | Our file is IQ4_XS, not a K-quant. |
| #6089 | Expert cache shrink under WDDM | closed | rejected | The shrink does not occur on this laptop. |

## Other engines

| Engine | Why we watch it | Last checked |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | The reference for correctness and the engine for other models. Local build b12974; newest release b13098 (2026-12-09). b13085 and later have #33682 (the sparse write path of a `q8_0` KV cache) and #33868 (fused GDN chains). Open for Qwen4: DFlash2 (#33695), an FP8 KV cache (#33912), prompt reading one group of layers at a time for experts in RAM (#33946). Measure llama.cpp again on b13085 or later. | 2026-12-09 |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | Qwen4 with experts on the CPU, sparse QSA prompt reading. The Qwen4 draft layer (#3083) is merged. Its CUDA build on Windows fails now (#3117; the fix #3119 is still open). | 2026-12-09 |
| [RustingStrata](https://github.com/RustingStudio/RustingStrata) | A Rust port of Strata (its own license). Compared in [EXP-0001](EXP-0001-engine-comparison.md). Versions 1.5.0 to 1.7.0: work stealing and one dispatch for each layer in the CPU expert path. 1.8.0 and 1.8.1 (2026-12-08): a 3-bit KV cache (`--kv turbo3`), a prompt buffer that borrows the coldest expert slots, the DFlash2 selector on the GPU. No Qwen4 numbers on an 8 GB card. | 2026-12-09 |
| [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | A fork of Strata with an engine for more model families. poly.10 to poly.12: AVX2 IQ4_XS and Q4_K kernels with the same output bits; normal thread priority for the CPU expert workers on Windows; 2-bit cold experts (`--cold-q2-lut`, changes the output). No release after poly.12; on 2026-12-08 about 35 commits in its own engine: opt-in AVX2 and AVX-VNNI kernels for up to 8 token rows, measured switches made defaults, a WDDM VRAM fix. | 2026-12-09 |
| [Strata8GB](https://github.com/arnavprabhu/Strata8GB) | A Strata fork for an RTX 4070 Laptop 8 GB with Linux. It keeps most of the KV cache in RAM (`--kv-resident 16384`) and has 2,028 expert slots at 256K [C]. The source of upstream #8693. No change after 2026-12-07. | 2026-12-09 |
| [qwen4-35b-flash2](https://github.com/zgsndzq/qwen4-35b-flash2) | A Strata fork on Windows 11 (RTX 4060 Laptop 8 GB, 32 GB): GSQ-RCO IQ3_XXS, `--kv-resident 8192`, `--expert-cache-per-layer`, 91.5 tok/s write at 128K [C]. | 2026-12-09 |
| [Basalt](https://github.com/jesdga95/basalt) | A Strata fork (MIT) for Blackwell GPUs only, on Windows and Linux, with its own model files (Qwen4-35B-A3B NVFP4: 34.4 GB). 150 to 370 tok/s on 12 and 16 GB cards at 66K [C]. On an 8 GB RTX 5060 Laptop: 46.5 tok/s at 32K with its file, 58.8 tok/s at 262K with a 45.9 GB file that a user made [C]; a stall on cards with 32 SMs or fewer was fixed on 2026-12-08 (#1920). Its 0.7.2 computes every missed expert on the CPU ([papers.md](papers.md)). A try needs a new 34 GB download (D-012), and the SSD would then have less than 15% free. | 2026-12-09 |
