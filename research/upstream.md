# Upstream watch

This page records the state of upstream and the upstream work that we watch.
We do not merge upstream releases any more; we port the commits that help here (decision D-018).
The procedure for a review and a port is in [docs/UPSTREAM.md](../docs/UPSTREAM.md).

## Upstream state

| Item | Value |
|---|---|
| Upstream | [Niko1221/Strata](https://github.com/Niko1221/Strata), MIT |
| Last merge | v0.2.27 (commit 117c554a8, released 2026-12-04), merged in d7f8ddda2. The last merge (D-018). |
| Newest release | v0.2.28 (commit e654c3151, 2026-12-05), reviewed on 2026-12-05 (below) |
| Reviewed up to | `209be8e61` (upstream `main`, 2026-12-05), reviewed on 2026-12-06 (below) |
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
| `2bdd134a2` | serve: a Qwen4 GGUF run starts with a bare `--vision` and keeps its picture reader | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)) | Pictures in the daily setup ([EXP-0014](EXP-0014-pictures.md)). |
| `8104ebcb2` | generate: the n-gram table's residency counts only the experts that the card does not hold | reject | Linux and HIP only. |
| `b31220194` | release stamp 0.2.28 | reject | Version numbers of the app. |
| `7132dafee` | Qwen4: a start never gives the engine a prepared file that is not on the disk | reject | Launcher logic; our run configs are written by hand. |
| `9fba4053a`, `ef12a9cfc`, `65e6b47da`, `fcffc7388`, `de888c46a`, `5d8593876` | the app, the Mac, the `.strata` engine and their tests | reject | Not used here. |

## Review after v0.2.28 (2026-12-06)

Upstream `main` has 60 commits after v0.2.28, up to `209be8e61`. 19 of them change the parts that we keep. Most of
them are installer, app and `.strata` engine work. 3 can help here.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `f9f5e3599` | serve: "Read pictures off" means no reader; the reader comes from the engine in use; a reader that cannot start never stops the engine | ported ([EXP-0018](EXP-0018-pictures-daily.md)) | Pictures in the daily setup: a fault of the reader must not stop the engine. Tested: HTTP 503 for the picture, text still works. |
| `ab98cf3af` | tests: two follow-ups to the picture gate | ported ([EXP-0018](EXP-0018-pictures-daily.md)) | Tests of the same picture path. Its change to `test_qwen4_vision_features.py` (upstream's `.strata` picture work, not in our tree) is left out. |
| `de8d8c508` | q4lite and spec: opt-in drafts for structured output; on the GGUF path, the suffix drafter | try | Can make JSON, tables and tool calls faster. It is opt-in, so the default output does not change. Its `engine/src/q4lite` part does not apply (Phase B1). |
| `162e5e90c` | qsa_prompt_attn: the Volta (sm_70) kernel body only in the sm_70 image | port (small) | Upstream compared the machine code: the sm_120 kernels do not change. Our binary loses the unused Volta kernel bodies. |
| `4d6733f90`, `ca4837d95`, `36743a2c6`, `c41053f02` | serve: the `thinking` and effort keys of a run config | reject | Our run configs do not set these keys. A later port in `serve/qwen4_kind.py` can need them as context. |
| `643dd5419`, `4d2338ae0`, `07e17e759`, `8146b8298`, `6bad54c29`, `5ff2acdc5` | the `.strata` tiers and `strata-q4-lite`: pictures, drafts, sm_70 | reject | Not in our tree (Phase B1). |
| `e1fa6a33b`, `8acaae625`, `f851376fc`, `b75e3b57a`, `ed0aa3f11` | Control, the installer and the CLI | reject | Not used here. |

Our changes on top of upstream:

| File | Why |
|---|---|
| `engine/include/strata/core/family_layout.hpp` | The tensor layout of the merged GGUF tensors |
| `engine/src/core/native_dense.cpp` | Serve the merged tensors as row ranges, with no copy |
| `engine/src/core/expert_source.cpp` | Windows: when the free commit is short, register the RAM copy after the allocation instead of a `cudaHostAlloc` that can keep its commit charge ([EXP-0011](EXP-0011-commit-double-charge.md)). When upstream merges #8207, measure both and keep the better one (D-018). The #3725 cut of the RAM copy to the shared GPU memory works with one GPU too, also for the whole copy, and it uses the pool that all GPUs share ([EXP-0017](EXP-0017-shared-gpu-memory.md)). |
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
| #8207 | Page-lock the RAM experts in 1 GiB pieces (Windows refuses one large `cudaHostAlloc`) | open | watch | The problem of [EXP-0011](EXP-0011-commit-double-charge.md). Driver-allocated pieces can keep the read speed that our registration costs (2.6%). |
| #7812 | Batched 256/8 router on CUDA | open | try | Saves time in each verify window when CPU experts are the limit. |
| #7786 | Draft layer with IQ4_NL experts | open | try | Can raise the draft acceptance. |
| #7916 | +0.7 to 2.3% `q4_lite` sm_120 write speed | open | try (kernel part) | The defaults part (`STRATA_GRAPH_PRIO=1`, `STRATA_LFUSE_PAIR=0`) is in our build as switches: bit-exact, not slower ([EXP-0013](EXP-0013-upstream-switches.md)). The T=1..8 router kernel is not ported. |
| #8017 | `STRATA_DF_PLE=1` default on sm_120 (CUDA 13) | open | used as a switch | In our build: bit-exact, not slower (EXP-0013). |
| #7951 | Bit-exact Q8 hyper-connection kernels, +1.3 to 1.9% | open | try | GPU work per layer is on our critical path (the GPU and the CPU do not overlap). |
| #7676 | Cap new CPU experts for each draft row | open | watch | Same limit as ours, but it changes the output. |
| #7878 | cuBLAS BF16 for the n-gram table and the router | open | watch | Measured at batches of 16 or more. |
| #7879 | QSA write attention, 64 slots in one launch | open | watch | Gains at batch 64, not at batch 1. |
| #7841, #7838, #7834 | GDN, dense INT8 and HC kernel changes | open | watch | Measured on wide windows (T=32) on an RTX 5090. |
| #7927, #7810 | DFlash2 drafter for Qwen4 | open | watch | Another drafter; compare with our draft layer later. |
| #8285 | Elastic KV pools for the draft layer in `strata-q4-lite`: up to 496 MiB less VRAM at 256K | open | watch | For upstream's `.strata` engine. The idea can free VRAM at 256K in our engine too, where the engine removes the draft layer. |
| #7896 | IQ2 formats for `q4_lite` on CUDA | open | watch | Only for IQ2 quants. |
| #7813 | MXFP8 MoE prompt reading for K-quants | open | rejected | Our file is IQ4_XS, not a K-quant. |
| #6089 | Expert cache shrink under WDDM | closed | rejected | The shrink does not occur on this laptop. |

## Other engines

| Engine | Why we watch it | Last checked |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | The reference for correctness and the engine for other models. Local build b12974; latest b12995. | 2026-12-04 |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | Qwen4 with experts on the CPU, sparse QSA prompt reading. | 2026-12-04 |
| RustingStrata | A Rust port of Strata. Compared in [EXP-0001](EXP-0001-engine-comparison.md). | 2026-12-04 |
| PolyStrata | A fork of Strata with an engine for more model families. Source of ideas (expert placement). | 2026-12-04 |
