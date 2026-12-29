# Upstream watch

This page records the state of upstream and the upstream work that we watch.
We do not merge upstream releases any more; we port the commits that help here (decision D-018).
The procedure for a review and a port is in [docs/UPSTREAM.md](../docs/UPSTREAM.md).

## Upstream state

| Item | Value |
|---|---|
| Upstream | [Niko1221/Strata](https://github.com/Niko1221/Strata), MIT |
| Last merge | v0.2.27 (commit 117c554a8, released 2026-12-04), merged in d7f8ddda2. The last merge (D-018). |
| Newest release | v0.2.44 (2026-12-25), reviewed on 2026-12-27 (below) |
| Reviewed up to | `464a7bde8` (upstream `main` after v0.2.44, 2026-12-25), reviewed on 2026-12-27 (below) |
| Engine version of the last merge | 0.1.74 |
| Our changes on top | About 3,000 new lines in 59 files of the engine and 4,700 in 69 files of the server (2026-12-28, ports and tests included), plus the removals of the phases A, B1 and B2 |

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
| `2bdd134a2` | serve: a Qwen4 GGUF run starts with a bare `--vision` and keeps its picture reader | ported ([EXP-0015](EXP-0015-ports-0.2.28.md)), removed on 2026-12-26 | Pictures in the run config ([EXP-0014](EXP-0014-pictures.md)). The code was for upstream's own Qwen4 setup (`serve/qwen4_kind.py`, decision D-027). The `vision` section of docs/RUN.md does not need it. |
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
| `162e5e90c` | qsa_prompt_attn: the Volta (sm_70) kernel body only in the sm_70 image | ported (2026-12-28) | Upstream compared the machine code: the sm_120 kernels do not change. Our binary loses the unused Volta kernel bodies. |
| `4d6733f90`, `ca4837d95`, `36743a2c6`, `c41053f02` | serve: the `thinking` and effort keys of a run config | reject | Our run configs do not set these keys. Their file, `serve/qwen4_kind.py`, is removed (2026-12-26, decision D-027). |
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
| `d6712de45` | ptxas makes wrong code for two byte stores of a Q8_0 scale (`F2I.U8.F16`) | ported (2026-12-28) | CUDA 12.9 and 13.0 are affected, and our tree had both places. They run only for a kept bf16 row (`--keep-canonical`, a layer split) and in the opt-in CPU-order path. The run config of docs/RUN.md does not use them [V]. |
| `44ec2414d` | the sm_86 hang, the T=1 FMA drift of the hyper-connection kernels, the fill without a profile | watch | `7baaabbb1` takes the sum-of-squares part back for the default kernel, to keep the output of 0.1.75.1. The `rsqrtf` part also changes the output: it needs the yardstick. |
| `eae0e2f63` | n-gram table: no `madvise` and no mutex for each row in the small-batch RAM gather | reject (2026-12-27) | For an n-gram table in RAM. Ours is read directly from the SSD [V]. |
| `188b6b1f0` | n-gram table: the read-ahead hints only for a locked table (#7930) | reject (2026-12-27) | For an n-gram table in RAM. Ours is read directly from the SSD [V]. |
| `1a8001cf7`, `7904b010e` | engine serve: a STOP right after a GEN line is not lost (#8275) | ported (2026-12-28) | A fault of the server protocol. |
| `2e2190a2e` | engine: a borrow whose donor is gone reads the prompt plainly (#7699) | ported (2026-12-28) | A cache miss must not stop the engine. |
| `a16119dac` | serve: a code fence right after `</think>` ends the thinking | ported (2026-12-21) | A code fence right after `</think>` gave empty answers with GSQ-RCO IQ3_XXS [C]. Our server uses the same parser. The base of the port of `6a134bcc2`. |
| `61aa7b809` | the draft layer at one stream: fused cluster pick and select (part of #8211) | try | The draft layer is on our critical path. Measure it here. |
| `0bf690c8b` | serve: a prefix that the chat template does not render alone | reject | Only the Strata app sends `strata_prefix`. |
| `97ef5ded8` | Qwen4 on Windows: keep VRAM and RAM free for the system (#8413) | reject | Launcher logic. Our run configs are written by hand. |
| `e5e06725c` | DirectFile: open a path in the ANSI code page on Windows (#8132) | reject | Our paths are ASCII. |
| `be5cfe651`, `aa611eaf7` | #7919 and its revert | reject | Together they change nothing. |
| `8c9f9c0cf`, `d706f598a` | sm_120: a bit-plane output head behind the build option `STRATA_BW_Q4_BUILD` (off) | watch | No measurement on a laptop. |
| `61c21fece`, `718e439e4` and others | the DFlash2 drafter for Qwen4 on CUDA | ported (`61c21fece`, [EXP-0030](EXP-0030-dflash2.md)) | It needs a drafter file of 0.8 GB and a large port. Two 8 GB laptops report 57 to 110 tok/s with it, on Linux and WSL2 [C]. |
| `10fdb5b7d`, `a46d0d133`, `e9ac43b33`, `822a1feac` | IQ1_S, IQ1_M and IQ2 experts on CUDA | watch | Only for the GSQ-RCO files and other IQ1 or IQ2 files. |
| The others | Strix Halo, RDNA, HIP, Metal, SYCL, the app, the installer, Control | reject | Not used here. |

Our changes on top of upstream:

| File | Why |
|---|---|
| `engine/include/strata/core/family_layout.hpp` | The tensor layout of the merged GGUF tensors |
| `engine/src/core/native_dense.cpp` | Serve the merged tensors as row ranges, with no copy |
| `engine/src/core/expert_source.cpp` | Windows: when the free commit is short, register the RAM copy after the allocation instead of a `cudaHostAlloc` that can keep its commit charge ([EXP-0011](EXP-0011-commit-double-charge.md)). Upstream #8207 changes only upstream's standalone engine (`engine/src/q4lite`), so there is nothing to compare (2026-12-13). The #3725 cut of the RAM copy to the shared GPU memory works with one GPU too, also for the whole copy, and it uses the pool that all GPUs share ([EXP-0017](EXP-0017-shared-gpu-memory.md)). |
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
| Removed paths | Phase A ([changelog](../CHANGELOG.md), 2026.12.1), Phase B1 (2026.12.4) and the code that nothing compiles or includes (2026.12.8), and the installer and the launcher (2026.12.9). The git history keeps them. |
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
  expert slots divided among the layers (`--expert-cache-per-layer`), `--pcie-frac 0.25`, five pool workers on the
  P-cores, and upstream's 20 GB trunk copy of shard 1. Its log shows 75 to 77% cache hits and about 2% of the experts
  over PCIe, about 24.5 ms for each window and about 2.65 tokens for each window. Our run config wrote 61.7 tok/s with
  answers of 128 tokens without thinking (greedy) and read 1,545 tok/s ([EXP-0020](EXP-0020-draft-layer-1207.md)): about
  34 ms for each window and about 2.1 tokens for each window [E]. The texts differ; this comparison is not measured
  here.

## Review of v0.2.30 (2026-12-13)

v0.2.30 (`68d642db5`, 2026-12-12) is upstream `main`. It has 119 commits after `3c18849d1`, and 43 of them change the
parts that we keep. No commit changes a default of our run: CUDA sm_120, the `q4_lite` shape, the GGUF with `--native`,
the `int8` KV cache [V]. Each new path needs upstream's Q4S pack format (the `.strata` v3 files), its standalone engine
`strata-q4-lite`, an opt-in switch, or HIP, Metal or SYCL. Upstream reports the same output and a speed within about 1%
with the new options off [C]. Upstream's "main route" for a Qwen4 tier that does not fit the card is the program
`strata`, which our build also makes (`--target strata`, `STRATA_GEOMETRY=q4_lite`) [V].

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `167e597dc` | Q4S: an expert layout, an expert source and a CPU pool that gives the same bits as the GPU | watch (code), try (method) | The code runs only for a Q4S pack. The method fits our formats: a scalar CPU reference copies the GPU warp (the lane order, the butterfly sum, the order of the FMA operations, an `exp` made from +, −, × and FMA, no FP contraction), and each GPU kernel and CPU tier is tested bit for bit against it [V]. See the precision step of Now item 1 ([ROADMAP.md](../docs/ROADMAP.md)). |
| `0053c807e`, `3b51d05bb`, `45daf80e6`, `0f0a9a6e2`, `bb1895244` | Q4S on the GPU and the CPU, fenced by `STRATA_HAVE_Q4S` | watch | Only for Q4S packs: a new download (D-012), and `q4lite` files that Phase B1 removed. |
| `04bc7e159` | SpecMoEOff++ and MoRE: a missed expert with two or more hits in a window goes over PCIe one time, the others go to the CPU pool | watch | `strata-q4-lite` only, all switches off [V]. Our engine has a router look-ahead and an adaptive draft policy [V]. Our pool is RAM-latency bound, so the gain is small [E]. |
| `c19bed9bd`, `29529a224` | n-gram table: batch reads of 65 to 256 rows | watch | A window of `--spec 3` reads 64 rows: no change here [V]. Port them with longer windows. |
| `0a3511b4f`, `916715005`, `067400028` | QSA: anchor sharing, an LSA indexer, bucketed decode graphs, a `k8v4` tensor-core prompt kernel | watch | Mostly `strata-q4-lite`. The `k8v4` kernel runs here only with `--kv k8v4` and `STRATA_QSA_K8V4_TC=1` [V]. |
| `2ab986f25`, `dac61886c`, `c1fb2a037`, `3da252681`, `f9fe657af` | Web chat: an unreadable picture goes back to the message box; the monitor shows no write speed from requests of one token | ported (2026-12-27) | Our server uses this page. They apply to our tree [V]. |
| `425fb1bea` | Web chat: attach `.mq4`, `.mq5` and `.mqh` files as text | optional | Harmless. |
| `89fb25d6b`, `6bd3ed374`, `ba3f128c5`, `58e819823`, `9c872600c`, `5173db096`, `44b637336`, `3b4c803c4`, `2a68dc2ca`, `9cb39c023`, `0f713f266`, `04d01fd56` | Prompt yield for batch slots; defaults for other GPU types (no sm_120 change); a header; Metal and HIP work; two GPUs; cache translation; a change and its revert; `strata-q4-lite` starts | reject | Not on our path [V]. |
| The others | Intel Arc, SYCL, Control, the app, packaging, tests | reject | Not used here. |

Pull requests and issues (state on 2026-12-13; details in the watch list below):

- #8693 and #8207 are open again. The `dot_avx2.cpp` part of #8693 applies to our file and keeps the same bits [V].
  #8207 changes only `engine/src/q4lite`, which our tree does not have [V].
- Our draft layer drafts over the full output head of 248,320 tokens: its folder has no `draft_vocab.bin` [V]. Our
  engine has a token subset for the draft head (`--mtp-draft-vocab`, the files `terminal/data/draft_vocab*.bin`) and a
  4-bit draft head (`--mtp-q4 head`). #9404 measured +5.5% with both [C].
- Issue #8820 (a Windows laptop with 8 GB of VRAM and our model): the write speed follows the size of the RAM copy.
- #8981 withdrew two of its claims on 2026-12-11.
- #9216 does not apply here: our run config never locks the n-gram table [V].
- #9646: on our GPU type under Linux, the PCIe probe at the start read 5.8 instead of 14.4 GB/s, and the PCIe share
  fell to 0.10 [C]. Check the probe line in our start log.
- No pull request reads experts from the SSD faster on Windows.

## Review of v0.2.31 to v0.2.34 (2026-12-19)

Upstream released v0.2.31 (2026-12-14), v0.2.32 (12-15), v0.2.33 (12-16) and v0.2.34 (12-18). Upstream `main`
(`eb6613fa6`) has 552 commits after `68d642db5`, and 253 of them change `engine/`. No commit changes a default of our
run (CUDA sm_120, the `q4_lite` shape, the GGUF with `--native`) or the decode's reads from the model file [V].
Upstream also decides the router look-ahead before the startup's unbuffered handles close, as our tree did before
[EXP-0024](EXP-0024-lookahead-start.md) [V].

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `1d087756e` | `STRATA_NATIVE_DENSE_ARENA`: one VRAM block for the native dense matrices (the form of #9395 in `main`) | try | Opt-in, the same bits [C]. A dry run applies it to our tree without conflicts (6 files, +312 and −39 lines) [V]. Our `native_dense.cpp` notes that 300 buffers of 6.73 MiB took 2,400 instead of 2,019 MiB on this GPU [V]: the saving can give the expert cache more slots. |
| `37fa448c6`, `87dff1716`, `50645d171`, `ac25cdf64`, `c6d703387` | `--spec-long-ctx N`: a request with a prompt of N tokens or more drafts one token for each verify window | try | Drafts only, the same output [C]. −1 to +6.5% from 3K tokens on an RTX 5070 12 GB [C]. About 20 lines. Measure `--spec 2` against `--spec 3` at 16K to 24K first. |
| `ad91cabfe`, `07796e887`, `e5e35d2d7`, `ea05812c1` | `STRATA_REPEATABLE`: the same tokens whatever the free RAM at the start | reference | It sets `--pcie-frac 0` and three switches that our tree has. A recipe for repeatable runs: add `--adapt-async 0`, and freeze the adaptive tier for runs of several requests [C]. |
| `765117fd6`, `e742df2fc` | Q4S tier: when RAM is short, the adaptive swaps exchange only experts that the RAM tier holds | try (the rule) | Q4S only. In our tree, a swap of an expert outside the RAM copy reads the file. Count these swaps with about 20 GiB free. |
| `83de0012c` (part) | `STRATA_KV_STREAM_FAST`, `STRATA_KV_HOST_LAZY` | watch | The fast copy acts only past 20,480 cells; the lazy page-locked KV copy is for Linux only [C]. |
| `4729427c5`, `3a91848c1`, `c93bd04f8`, `e63682069` | sm_120 kernels with the same bits as the defaults (`STRATA_HC_SOA128`, the int8 prompt attention) | watch | They build on v0.2.29 code that our tree does not have: large ports [C]. |
| `78cb38b35`, `0e0c7eb30` | `STRATA_KQP_SPILL`: the predicted experts go to extra VRAM slots over PCIe | reject | It needs about 0.3 GiB of free VRAM, and the GPU then computes these experts instead of the CPU: other output bits [V]. |
| The others | AMD (91 commits), parallel serving and KQP (35), RTX 30 (23), Metal (18), SYCL (14), Q4S and `strata-q4-lite` (14), packaging; kernels for verify windows of 8 tokens or more and for K-quant files | reject | Not used here. |

Pull requests (state on 2026-12-19):

- #10251 (open, 2026-12-18): `--aux-cpus` on Windows (`SetProcessDefaultCpuSets`) moves the helper threads, also
  those of the CUDA driver, away from the CPU pool's cores. The same bits; read speed +13% with faster local kernels
  [C]. Try it: the pool uses 6 P-cores, and 12 E-cores are free.
- #9961 (open): `STRATA_CPU_WARM`. Idle pool workers predict layer l+1 with a 4-bit router copy and load the predicted
  experts of the RAM copy into the L3 cache. No numbers [C]. Its predictor could also drive the reads from the file.
- #9798 (open): whole-layer reads at the start (50 to 29 s) [C]. The start time only.
- #9624: rejected. It prunes the output head for sampled verify windows in upstream's standalone engine only.
- #9646: our GPU type with Linux and GSQ-RCO-IQ3_XXS at 128K. All experts fit in RAM; write 96.6 to 113.6 tok/s [C].
- #9847: an RTX 5060 Laptop with a Core Ultra 9 on Windows. The pool stalls with 15 P- and E-core workers and about
  0.7 GiB of free VRAM [C]. Our run config uses 5 P-core workers.
- #9445: with `STRATA_VHEAD_BITPLANE=1`, one shared flag gives stale logits to sampling [C]. Our run config does not set
  this switch.

## Review of v0.2.35 to v0.2.36.1 (2026-12-21)

Upstream released v0.2.35 (2026-12-19) and v0.2.36 (2026-12-20). v0.2.36.1 changes only the engine of the new model
family. Upstream `main` (`69332f62e`) has 671 commits after `eb6613fa6`. The releases add NemoChonk-Nano-95B-A7B, a
mixture of experts with 95B parameters and 7B active parameters, with its own engine (`strata-nemochonk`) and packs of
35.53 GiB and 47.22 GiB. The release notes of v0.2.36 say that the Qwen4 engines have no code changes [C]. 16 commits
change files that our build compiles. Each one is for HIP, AMD cards, the new family or a version number [V]. No
commit changes our run.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `5e36f6cca`, `675a56201` | The cost-aware draft window on RDNA2 and RDNA3; the Q4S page-locked tier and a streamed KV cache on HIP | reject | HIP and AMD only [V]. Our tree has the cost-aware window (`STRATA_SPEC_COST=1`). It is on by default only for the DGX Spark (sm_121): decode 1.047 times, 24 of 24 answers byte-identical [C]. Measured here: no gain ([EXP-0026](EXP-0026-draft-layer-precision.md)). |
| `18c528b4f` | serve: a tool call with no `</parameter>` closers is read (#10203) | reject | It is for Hy4-Flash, a family that this fork removed; Qwen4 writes the closers [V]. It was ported on 2026-12-21 and taken out the same day: when a file quotes tool calls, the rule cuts the file at the first quoted `</tool_call>` and delivers a quoted call as a real one [V] (`terminal/serve/test_parser_quoted_calls.py`). |
| `6a134bcc2` | serve: a tool call right after prose in the reasoning is a tool call (#10174); a call right after `</think>` and a quote ends the thinking (#10195) | ported (2026-12-21), with stricter rules | Before, such an answer came back empty [C]. It needs `a16119dac` first. Its rule for a quote before `</think>` (#10195) also took an opening quote and delivered a quoted call [V]; ours needs a closing quote. A call behind prose counts only when no answer follows. |
| `c65f7f2e4` (`server.py` part) | serve: an explicit `min_p` of 0 reaches the engine | reject | It changes only the branch of `sampling_keys` for the NemoChonk engine, whose model card sets `min_p` 0.005. The branch of our engine is not changed upstream [V].  |
| `ab93979ed`, `3a9b78bea`, `1b4d778e8`, `9a9d0c94f`, `dbab76d41` | serve: `prompt_cache_key` as a slot hint, `service_tier`, the messages of the server window | reject | Batch slots, or no change for one request at a time. |
| `aacaa345c`, `a384de0a0`, `e3ecf5e02`, `dfffa267e` and the others | NemoChonk: its engine, packs, server parts, tokenizer and tests; the HIP builds of its engine | reject | A new family with its own engine. Its smallest pack is larger than the RAM and the VRAM of this laptop together [V]. |
| The others | Control, the app, AMD, Intel Arc, Metal, packaging | reject | Not used here. |

Pull requests (state on 2026-12-21):

- #8076 (open since 2026-12-05; not in our earlier reviews): on Windows, the CPU pool reads the experts of the GGUF in
  place directly from the mapped file (`zc_roles`), and one `PrefetchVirtualMemory` call asks for a layer's experts.
  RTX 5060 Laptop 8 GB, 24 GB of RAM, UD-Q3_K_XL with `--mmap-experts`: the work before each round 136.7 to 25.6 ms,
  decode 17.30 to 24.17 tok/s (+39.7%), 64 of 64 tokens the same [C]. Our tree has this path, but `claim_todo` admits
  an expert only after a residency query that works only on Linux (`cached_bytes`), so the path was never on with
  Windows [V]. Ported on 2026-12-21 ([EXP-0027](EXP-0027-same-bits-ports.md)).
- #8693: rebased on 2026-12-20; the same five parts. For us: the scales in registers of `dot_avx2.cpp` (the same bits)
  and the reuse of prefetched n-gram table rows when a verify window is shorter than the prefetch.
- #10453 (open, 2026-12-20): upstream's engine reads a Qwen4 GGUF as it was downloaded: maps of byte ranges instead of
  a trunk view, a pack and a draft layer folder (74 MB instead of about 18 GB of extra files) [C]. With it, a
  comparison of upstream's engine and ours needs no large write (D-012).
- #10198 (a stack of exact paths for decode, prompt reading and batch slots: RTX 5090, raw decode +10.2% [C]) and
  #10502 (162 community pull requests on top of #10198): watch. They are too large to port.
- #8945 (bit-exact 16-lane and 8-lane IQ expert rows for `n_embd` 2048 and an expert width of 512, on by default only on
  sm_86): watch. Its rows are for the IQ3 files of GSQ-RCO.
- #10179 (`--ple-io anon`, the n-gram table in anonymous memory): reject. It needs RAM for the whole table.
- #10251 (`--aux-cpus` on Windows): still open, no change.

## Review of v0.2.37 (2026-12-22)

Upstream released v0.2.37 with engine 0.1.89 on 2026-12-21. Upstream `main` (`7c98495a3`) has 6 commits after
`69332f62e`. One of them, `642d27b6a`, holds the whole release: 756 files, 340 pull requests. Nothing of it can be
cherry-picked, so we port from the pull requests or from the earlier commits. Its table of results has no 8 GB card [C].

Measured here against our engine ([EXP-0031](EXP-0031-upstream-0.2.37.md)): the same speed within the noise. With the
draft layer, upstream writes 97 and ours 92 tok/s; with DFlash2, 95 and 96 tok/s. Ours keeps 1.5 to 2 GiB more RAM free.
Upstream's CPU pool was faster; its parts for our formats are ported.

| Part of the release | Decision | Reason |
|---|---|---|
| The CPU expert pool and its kernels (IQ4_XS gate and up rows, Q4_K down rows) | ported (five parts, [EXP-0031](EXP-0031-upstream-0.2.37.md)) | The same output bits; the pool needs 9% less time. |
| 22 speed switches by default on small RTX 50 cards, with the kernels of #8211 | watch (the read speed) | In upstream's engine they give +28% read speed and +1.5% write speed here [V]. Our engine has 12 of them and reads 5% slower than upstream. |
| DFlash2 for Qwen4 is the default drafter (`61c21fece` and later commits) | ported ([EXP-0030](EXP-0030-dflash2.md)) | Measured here with a stricter threshold and less VRAM than upstream's version. |
| The selector tables in BF16 on cards of 16 GB and more, in Q4_0 on smaller ones (#10459) | not needed | Q4_0 and BF16 tables wrote at the same speed here [V]. Ours stay in RAM, so their size does not matter. |
| The use of the experts starts from the prompt's routing ("usage seeding", first answer +18 to +33% [C]) | rejected | An answer uses other experts than its prompt: the set that the prompt would choose holds 26 to 39% of the expert work, the adaptive tier reaches 60 to 70% ([EXP-0028](EXP-0028-ram-copy-follows-the-use.md)). |
| Promotion of experts from RAM to VRAM without a wait (adaptation stalls −40.5% [C]) | not needed | Our adaptive tier runs beside the windows (`--adapt-async 1`): the wait is 0.5 ms of a window of 28 ms [V]. |
| The split of the missed experts between CPU and PCIe measures itself (`CpuMoeMissPool`) | not needed | Our engine has the measured share (0.30 to 0.50 here). Without a share (`--pcie-frac 0`) the windows are as fast: 26.0 against 26.1 ms [V]. |
| One VRAM block for the dense weights (#9395, `1d087756e`) | done in another way ([EXP-0029](EXP-0029-dense-blocks.md)) | A few blocks give the same VRAM with less code. |
| A Qwen4 GGUF runs as downloaded (#10453) | not needed | Our engine reads the GGUF in place since the fork. |
| serve: reasoning that a client dropped from the history is restored, so the cached prefix is used again (#10018, kelvincht) | ported ([EXP-0033](EXP-0033-replies-read-again.md)) | Some clients send the history without the reasoning. Then the server reads the last answer again. |
| `k8v4`: the fix for the KV blocks that come back from RAM (#10405, Geekmemz) | port before a test of `k8v4` | The roadmap has a test of `k8v4`. |
| `--kv-grow` keeps the hot experts, and a guard in `lend()` (#8399, lgdevlop) | watch | Our run config keeps the KV cache in RAM and does not use `--kv-grow`. |
| The conversation cache changes in one step (#9486, rocktboy1982) | watch | Our run config sets `--conversation-cache-mib 0`. |
| The n-gram drafter resets in linear time (#10043, yidinghan); the n-gram table's rows are asked for earlier (#10462, Alon-W) | watch | Small parts of a window here. |
| The vision tower runs on the CPU for cards below 23 GB | not needed | Our run config for pictures has it already ([EXP-0018](EXP-0018-pictures-run-config.md)). |
| The app, the installer, Control, HIP, SYCL, Metal, batch slots, other model families | rejected | Not used here. |

## Review of v0.2.38 to v0.2.44 (2026-12-27)

Upstream released v0.2.38 to v0.2.44 from 2026-12-22 to 2026-12-25. Upstream `main` (`464a7bde8`) has 303 commits after
`7c98495a3`. 93 of them change files that our tree has. Most of the work is for other models with their own engines:
Muse-Glimmer 1.5, DeepSeek-V4.1-Flash-1214, Hy4.1-Flash and new files for NemoChonk. No commit changes a default of our
run [V].

The review of v0.2.37 missed parts of its server, because the release is one commit with 340 pull requests. This time
upstream's tests of the server ran against our code: a test that fails can show a behaviour that we do not have. The
second table lists what came out of it.

| Commit | Subject | Decision | Reason |
|---|---|---|---|
| `e08288313` (#8765, NentoR) | A verify window that is dropped after a STOP leaves the session as it was before | ported | Our engine had the fault [V]: the window moves the n-gram history and the tails of the attention index forward, and only a commit corrects them. The next message then starts from a wrong state. |
| `1080bd06f` (#11211, router0mail) | The price of a lookup window size is checked again after 16 rounds, not 300 | ported | The first rounds of a size are its slowest. It acts only on sizes that the drafter does not use, so it needs `--lookup-max-t` with DFlash2. |
| `5eedc4a7a` (#10738, #10775) | The bounds of the KV stream; a GPU that is gone ends the engine at once | ported in part | Left out: other streams for the drafter (AMD), and the read-ahead of a mapped Q8_0 or BF16 table (ours is IQ4_NL with direct reads). |
| `765a276b2` (#11220, Szilagyi-Sandor-Matyas) | A tool argument that holds XML `<parameter>` elements stays whole | ported | Before, the client got a cut file as a complete one [V]. The parts of #10203 stay out (see the review of v0.2.36.1). |
| `046799b28` | A code block right after `</think>` is the answer | ported in part | Left out: the special token `</think>` always ends the thinking. If the model quotes the tag with this token, a quoted tool call would run. It needs a test with the model. When a request has tools, our rule for the code block holds only behind inline code that is closed: without that, a call that the thinking quotes ran [V]. |
| `71ccbcd01`, `497e8ae9c` (#10785, #10919, Burntgogi) | Invisible characters in the name of a tool | ported | The part of the shared parser. |
| `8f301fa62` | The answers name their character set | ported | Windows PowerShell 5.1 showed other characters than ASCII wrongly. |
| `b8aeaff3d`, `50c9dc11c` (#10715, theCosmicCrafter) | A picture that is in the cache, or cannot be read, does not start the picture reader | ported | With a picture in a tool result, each later turn started the reader: 1 GiB of RAM and a 9% slower write speed for a minute [V]. |
| `e93a95ef5` (#10852) | The PCIe probe wakes the link of a laptop GPU | not needed | 28 of 28 starts here read the full 28.6 GB/s [V]. |
| `4cca98245` (#11036) | One read of each layer fills the VRAM and the RAM copy at the start | not needed | The VRAM part takes 1.2 s of a start here [V]. |
| `d79700b21` (#11210) | Each lent expert slot is filled again after a prompt | not needed | Our tree does not have the tracker with the fault: it fills each lent slot again [V]. |
| `3d8ea1927` (#10654) | The limit of the shared GPU memory with one GPU | done in another way | [EXP-0017](EXP-0017-shared-gpu-memory.md) counts the use of all adapters. |
| `c88f6a47c`, `b16be0cb3`, `974e0ff52` | The CPU pool on P- and E-cores, on Linux, and its PCIe limit | not needed | Our pool has five workers on P-cores. The rest is for Linux or for a pool that our tree does not have [V]. |
| `da489eee1`, `74b5ae982`, `aa498cb89`, `1c8ea6ebf` | `STRATA_PLE_COMPACT`, the layer-major prompt path, the Loop adapter, the bit-plane head | not needed | Off in our run [V]. |
| `564d85431`, `96d5c5ee2` (#8121) | Streams as HTTP/1.1 chunks | watch | A client sees when a stream breaks off. No fault with our clients is known. |
| `0f2e895f9` (#11115), `545456d15` (#11113) | `POST /v1/completions` with a raw prompt; `max_tokens` in the run config | watch | New functions. Port them when a client needs them. |
| `8adbe5398` | A new design of the web page | watch | 25 files. Our page works. |
| `a01307683`, `1c1c7063a` | The thinking that a template closes itself; the thinking budget before the loop stop | not needed | Qwen4's template closes the thinking only when it is off [V]. The other two options are off in RUN.md. |
| `2d573a6bd`, `96c093d49`, `efa72cd37` | Parked conversations on the SSD | reject | Our run config has no conversation cache. |
| The others | Other models, HIP, SYCL, Metal, Volta, batch slots, the app, the installer, packaging | reject | Not used here. |

Parts of v0.2.37 that the earlier review missed:

| Part | Decision | Reason |
|---|---|---|
| The second try for a broken tool call, for Qwen4 | ported | Different here: the second reply opens as the Qwen4 template does. |
| #9857 (celvin): a tool call in the history as the model wrote it | ported | [EXP-0033](EXP-0033-replies-read-again.md). The store keeps digests, not whole files. |
| #10018 (kelvincht): the thinking that a client dropped comes back | ported | EXP-0033. The store is bounded by its size, and no text goes to the log. It finds a reply by the whole conversation before it, as the open #11314 does, with the tools and the system messages. The thinking is left out when the prompt fills 85% of the context. |
| JSON answers with a code block in a value; the stop of a picture reader that is gone | ported | Two small faults that upstream's tests showed here. |
| #8562 (macek-systemart): the end of a spent thinking budget as the template writes it | ported | EXP-0033. Here also for a forced call. |
| #4078: a quote that the model does not close does not keep a call open | reject | It ran a quoted call when a reply ended inside a value: 361 of 24,882 random texts, and none without the rule [V]. Only the search in linear time is ported. |
| `continue_final_message`, `preserve_thinking` for each request, the switches of a template | watch | New functions of the API. |

From the open list of v0.2.28 to v0.2.30, now ported: `1a8001cf7` and `7904b010e` (#8275: a STOP right after a request
is not lost), `2e2190a2e` (#7699), `d6712de45` (the compiler fault with FP16 scales), `162e5e90c` (no Volta kernel in
our program), and the web page fixes `2ab986f25`, `dac61886c`, `c1fb2a037`, `3da252681` and `f9fe657af`. Rejected:
`eae0e2f63` and `188b6b1f0`, because they are for an n-gram table in RAM, and ours is read directly from the SSD [V].

Our own changes from this round:

- **A call that breaks off goes on.** The second try works only on text that the client does not have yet. The server
  now continues a call that the client knows already, with the end token banned for one token (the way of upstream's
  `think_eos_ban`).
- **A prompt repeats the tokens that the model wrote** (`terminal/serve/held_tokens.py`). Upstream has open reports of
  replies that are read again because the tokenizer splits them otherwise (#11149, #8166), and no fix for this engine.
  The same change keeps white space that the model wrote beside a tag ([EXP-0033](EXP-0033-replies-read-again.md)).
- **The control tokens decide where a call ends.** Upstream's parser reads only the text, with many rules for quotes.
  With real replies of Qwen4, these rules cut files and ran quoted calls ([EXP-0033](EXP-0033-replies-read-again.md))
  [V].
- **A call right behind a code block.** When an answer ends with a code block, Qwen4's template puts `<tool_call>`
  directly after the closing fence. The parser of upstream (state of v0.2.44) sends the tag to the client as text and
  runs the call. The next prompt then has the tag twice. Ours gives the tag to the call [V].
- **The parser looks for each tag of a long value once.** Upstream's code for XML elements in a value (#11220) reads the
  whole value again for each piece of the stream: 13 s of CPU for a file of 30 KB [V].
- **A window waits only for the n-gram rows of its own tokens**. The server asked for the rows of all
  seven drafts and waited for all of them, also when `--draft-conf` let two into the window. The lead came from the
  fork [strata-relic](https://github.com/KyokoTanaami/strata-relic).

Pull requests and issues (state on 2026-12-27). On 2026-12-22, upstream closed many pull requests in a cleanup. Among
them are #8076, #8693, #8207, #10251 and #9961 of the watch list. That is no verdict. #8945, #10198 and #10502 went into
v0.2.37.

| Number | Subject | Our status | Reason |
|---|---|---|---|
| #10371 (salihyesil59) | `--vram-physical`: the size of the expert cache from the card's own free memory, not from the budget of Windows | ported; in the run config since 2026-12-28 (decision D-030) | 7,807 instead of 7,043 MiB free on this laptop: 471 more expert slots, write +5.4%, read +4.5% ([EXP-0034](EXP-0034-engine-round-0.2.44.md)) [V]. RTX 4060 Laptop 8 GB with Windows: 1,881 to 2,538 experts, write 73.3 to 77.8 tok/s, the ranges overlap [C]. Past the budget, Windows can move GPU memory to the RAM. |
| #7999 (RubenTorney) | `--lookup-max-t` with the DFlash2 drafter: copy windows longer than the 8 rows of the drafter | ported; in the run config with 12 since 2026-12-28 (decision D-030) | Edits of files are about 5% faster with 12, and 16 is not better ([EXP-0034](EXP-0034-engine-round-0.2.44.md)) [V]. |
| #9334 (g0083) | The read-ahead of the n-gram rows follows `--draft-conf` | done in another way | The same fault. Ours also waits only for the rows that the window needs. |
| #12050 (i-Vladimir-i), #11850 (router0mail) | The picture reader prepares a picture as Qwen does | ported | Codes in small tables: 2 of 8 to 8 of 8 correct [C]. |
| #11177 (Szilagyi-Sandor-Matyas), #10915 (VitalyAnkh), #12025 (matias-casal), report #12079 | Valid JSON arguments, no delay in a stream, the token count without tools, a locked log file | ported | Small faults that we had [V]. Of #10915 only `TCP_NODELAY`. |
| Basalt #2526 (larryllr) | A shorter decode of IQ4_XS rows | ported | The same bits. 1 to 5% less time for rows of two or more tokens [V]; one token takes another path. |
| #9539 (osnoser1) | `STRATA_ZERO_COPY_COMBINE`: the GPU reads the CPU rows from the RAM directly | try | About 40 copies less for each window, the same bits [C]; 0.1 to 0.3 ms [E]. In `main` since v0.2.37. |
| #9443 | A tensor-core kernel for the Q6_K output head from three rows up | try | Our drafter sends seven rows through the whole head in each window [V]. No number for our card. Measure the head first (`STRATA_DF2_PROFILE=1`). |
| Report #11840 | A stall after the engine loads again, with `STRATA_FILE_RELEASE=1` | watch | Our run config sets this switch. The reporter shares the card with another program. Not seen here. |
| #12073, #11584, #11582, #11777, #11390, #11239 | RAM guards, expert skipping, parser rules | reject | Our engine gives RAM back already; or no gain, or a loss of quality, or weaker rules than ours. |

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
| #8207 | Page-lock the RAM experts in 1 GiB pieces (Windows refuses one large `cudaHostAlloc`) | open again since 2026-12-09 (rebased) | reference | It changes only `engine/src/q4lite`, upstream's standalone engine, which our tree does not have [V]. Our RAM copy ([EXP-0011](EXP-0011-commit-double-charge.md)) is another code path, so there is nothing to compare. The idea (pieces of 1 GiB) stays a reference. |
| #8693 | Qwen4 on 8 GB GPUs: AVX2 scales in registers, work stealing with L3 prefetch on P- and E-cores, reuse of prefetched n-gram rows | open; rebased on 2026-12-20 (the same five parts) | ported (the `dot_avx2.cpp` part, [EXP-0027](EXP-0027-same-bits-ports.md)) | The CPU expert path of an RTX 4070 Laptop 8 GB with an i9-13900H: write +21% [C]. Its `dot_avx2.cpp` part keeps the same bits; here the gate and up rows are 4% faster, too little for the write speed. The other parts are for pools on P- and E-cores, the n-gram rows and DFlash2. |
| #8456 | Windows: read the n-gram table through the OS file cache | closed 2026-12-08 (housekeeping) | try | 20.9 times less n-gram I/O for a 2K prompt (Xbox Ally X, BitLocker) [C]. Output the same. |
| #8953 | Benchmark: RTX 5060 Laptop 8 GB (our GPU), UD-IQ4_XS, engine 0.1.77, DFlash2, 128K to 1M | open | reference | 256K: write 100 to 113 tok/s, read about 1,875 tok/s with a 4K prompt [C] (see the review of 2026-12-09 above). Its log: at 256K the arena (`STRATA_ARENA_PIN_GIB=7`, `--ram-keep-gib 0`) loaded with 23.4 GiB of RAM available at the start. At 1M, `STRATA_RESIDENT_HEADROOM_GIB=0.8` gave a RAM copy of 16.05 GiB (locked with `VirtualLock`, not page-locked) with 18.10 GiB available, and no reads from the file [C]. |
| #8981 | Benchmark: RTX 5070 Laptop 8 GB, WSL2, UD-IQ4_XS, engine 0.1.77 to 0.1.79, 32K to 512K | open (revised 2026-12-11) | reference | WSL2 with 26 of 31.4 GiB: all experts in RAM (`--ram-keep-gib 2`), `k8v4` with `--kv-grow` (the KV cache in VRAM), DFlash2 with `--spec 6`: 101.7 tok/s at 32K, 70 to 115 tok/s up to 512K [C]. The revision withdrew "a 4-bit KV cache beats `int8`" and "`--spec 6` beats 4": its speed drifts by 10 to 25% [C]. `--kv-resident` turns `--kv-grow` off without a message [C]. Its E-core-only pool does not help on Windows here ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)). |
| #9404 | Run-config keys for `--mtp-q4`, `--spec-min-p` and the token subset of the draft head | open (2026-12-12) | try (the options) | `--mtp-q4 head` with a token subset: the draft head reads 68.2 instead of 128.9 MiB for each step, write +5.5%. `--spec-min-p` 0.3 or 0.7 was 7 to 8% slower than 0.5 [C]. Our engine has both options, and our draft layer drafts over the full head [V]. |
| #8820 (issue) | Write speed and the size of the RAM copy (RTX 4070 Laptop 8 GB, 31 GiB, Windows, Qwen4-35B-A3B) | open (2026-12-12) | try (the headroom) | A RAM copy of 9.35 GiB wrote 15.9 tok/s, one of 11.58 GiB 60.2 tok/s. `STRATA_RESIDENT_HEADROOM_GIB=2` made the copy 12.97 instead of 9.64 GiB. With `--ram-keep-gib 0` the arena loaded with 21.0 to 22.8 GiB available [C]. |
| #9395 | One VRAM block for the dense weights instead of 490 allocations that the driver rounds up to 2 MiB | in upstream `main` as `1d087756e` (`STRATA_NATIVE_DENSE_ARENA`, opt-in) | done in another way ([EXP-0029](EXP-0029-dense-blocks.md)) | 548 MiB less VRAM (Linux, CUDA 13.5) [C]. Here a few blocks save 516 MiB: 325 more expert slots. |
| #10251 | `--aux-cpus` on Windows: the helper threads leave the CPU pool's cores | open (2026-12-18) | try | The same bits; read speed +13% with faster local kernels, write speed not measured [C]. |
| #8076 | Windows: the CPU pool reads the experts of the GGUF in place from the mapped file (zero copy); one `PrefetchVirtualMemory` call for each layer | open (2026-12-19) | ported ([EXP-0027](EXP-0027-same-bits-ports.md)) | Here: write +7.8% with a fixed RAM copy of 11 GiB; +11% with about 20 GiB of free RAM at the start, together with two smaller changes (five pairs of runs). The same output. |
| #10453 | Run a Qwen4 GGUF as downloaded: maps of byte ranges instead of about 18 GB of extra files | in v0.2.37 | not needed | Upstream's engine also reads our pack as it is ([EXP-0031](EXP-0031-upstream-0.2.37.md)). |
| #10198, #10502 | Exact paths for decode, prompt reading and batch slots; 162 community pull requests on top of them | open (2026-12-21) | watch | RTX 5090: raw decode +10.2% [C]. Too large to port. |
| #8945 | Bit-exact 16-lane and 8-lane IQ expert rows for the Qwen4 shape (`n_embd` 2048, expert width 512) | open (2026-12-19) | watch | On by default only on sm_86: +0.8 to +4.2% with IQ3_XXS on an RTX 3060 Ti [C]. |
| #10179 | `--ple-io anon`: the n-gram table in anonymous memory | open (2026-12-19) | rejected | It needs RAM for the whole table (the 11.5 GB of shard 2). |
| #3086 | Windows: one `PrefetchVirtualMemory` call for a layer's CPU experts on a helper thread; a newer request replaces a queued one | closed (housekeeping) | try (the method) | RTX 5070 12 GB, 32 GB RAM: warm chat 60.2 to 67.9 tok/s, write after a 20K document 14.7 to 23.9 tok/s, the same logits [C]. Each call costs about 0.2 ms, also for pages in RAM [C]. |
| #1324 | Windows: a part of the RAM budget keeps the experts that the decode read (an LRU that shrinks when RAM is short) | closed (housekeeping) | try (the method) | 10 GiB by profile and a 4 GiB LRU wrote 47.0 tok/s, 14 GiB by profile 41.9 tok/s (2x RTX 5060 Ti, 64 GB) [C]. |
| #9216 | Windows: the release of the n-gram table's lock frees its RAM | open (2026-12-10) | reference | Our run config reads the n-gram table directly and never locks it [V]. The fix does not change the RAM that the arena needs. |
| #8805 | Benchmark: RTX 3090, engine 0.1.77: the draft layer of 2026-12-07 against DFlash2 | open | reference | With all experts in VRAM, the draft layer wins on prose and on code without thinking, DFlash2 on code with thinking [C]. |
| #8558 | Benchmark: RTX 5070 Laptop 8 GB, Windows 11, upstream 0.2.28, 64K context | open | reference | Write 23.5 tok/s (chat), read 1,240 tok/s (4K prompt) [C]. The engine kept 6.28 GiB of experts in RAM. |
| #7812 | Batched 256/8 router on CUDA | closed, in upstream `main` as an opt-in part of #8211 | watch | Saves time in each verify window when CPU experts are the limit. |
| #7786 | Draft layer with IQ4_NL experts | closed 2026-12-08 (housekeeping) | tried | A draft layer with IQ4_NL experts probably accepts more drafts, but takes 133 expert slots: no gain here ([EXP-0026](EXP-0026-draft-layer-precision.md)). Its tool (`terminal/tools/qwen4_mtp_rt.py`) is in upstream `main` as `1810de1e4` and in our tree since v0.2.27. |
| #7916 | +0.7 to 2.3% `q4_lite` sm_120 write speed | closed, part of #8211 (opt-in) | used as switches | The defaults part (`STRATA_GRAPH_PRIO=1`, `STRATA_LFUSE_PAIR=0`) is in our build as switches: bit-exact, not slower ([EXP-0013](EXP-0013-upstream-switches.md)). The T=1..8 router kernel is not ported. |
| #8017 | `STRATA_DF_PLE=1` default on sm_120 (CUDA 13) | closed, part of #8211 (opt-in) | used as a switch | In our build: bit-exact, not slower (EXP-0013). |
| #7951 | Bit-exact Q8 hyper-connection kernels, +1.3 to 1.9% | closed, part of #8211 (opt-in) | watch | GPU work per layer is on our critical path: about 13 ms of each 3-token window are GPU work outside the experts ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)). |
| #7676 | Cap new CPU experts for each draft row | closed 2026-12-08 (housekeeping; its author ports it again) | watch | Same limit as ours, but it changes the output. |
| #7878 | cuBLAS BF16 for the n-gram table and the router | closed, moved to issue #8454 | watch | Measured at batches of 16 or more. |
| #7879 | QSA write attention, 64 slots in one launch | closed, part of #8211 (opt-in) | watch | Gains at batch 64, not at batch 1. |
| #7841, #7838, #7834 | GDN, dense INT8 and HC kernel changes | closed | superseded | Parts of #8211 replace them. |
| #7927, #7810 | DFlash2 drafter for Qwen4 | in upstream `main` (`61c21fece`), the default since v0.2.37 | ported ([EXP-0030](EXP-0030-dflash2.md)) | An option here: write +6 to +9% with a stricter threshold and less VRAM than upstream's version. |
| #8285 | Elastic KV pools for the draft layer in `strata-q4-lite`: up to 496 MiB less VRAM at 256K | closed 2026-12-08 (housekeeping) | watch | For upstream's `.strata` engine. With the KV cache in RAM ([EXP-0019](EXP-0019-kv-in-ram.md)), the draft layer here takes 324 MiB of VRAM. |
| #7896 | IQ2 formats for `q4_lite` on CUDA | closed, part of #8211 | watch | Only for IQ2 quants. |
| #4039 | Smaller prompt scratch for larger `--prefill auto` chunks | open | rejected | Its main part does nothing with the fused prompt experts of our file. |
| #7813 | MXFP8 MoE prompt reading for K-quants | closed, part of #8211 (opt-in) | rejected | Our file is IQ4_XS, not a K-quant. |
| #6089 | Expert cache shrink under WDDM | closed | rejected | The shrink does not occur on this laptop. |

## Other engines

| Engine | Why we watch it | Last checked |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | The reference for correctness and the engine for other models. Local build b12974; newest build b13171 (2026-12-11). b13085 and later have #33682 (the sparse write path of a `q8_0` KV cache) and #33868 (fused GDN chains); b13146 and later have #33963 (the expert cache lookup inside the CUDA graph: 2.8 to 6.0% less time for each token [C]). Open: #34267 (the CPU share inside the graph: 9.3% less time at a share of 0.5 [C]); #34304 (a two-stage output head: a 1-bit copy scores all 248,320 rows, then the best 1,024 are scored again; the top-1 is among them 99.91% of the time [C]); DFlash2 (#33695); an FP8 KV cache (#33912); #33774 (the KV cache in RAM: 53.6 against 58.9 tok/s with the KV cache in VRAM, RTX 5070 Laptop 8 GB, Windows, 32K [C]). The maintainers chose #33473 over #33946. Measure llama.cpp again on b13146 or later. On 2026-12-21: b13568. #33695 (merged 2026-12-16) fixes DFlash2 for Qwen4-35B-A3B: the drafter must read the tapped layers' mixed attention input, not the mean of the hyper-connection streams [C]. #34267 (the CPU share inside the CUDA graph) is merged: −4.3 to +0.7% time for each token on an RTX 5090 with Windows [C]. #34122: the norm kernel writes the 8-bit activation rows one time, +3%, the same bits on sm_120 [C]. Open: #34747, one warp for each row when K is 1,024 or less: write +4.6 to +5.9% on an RTX 5060 Ti with UD-IQ4_XS, about half of the experts on the GPU, but another order of the sums [C]. Issue #34491: two builds or two backends of Qwen4 differ by a mean KLD of about 0.03, also CPU against CPU [C] (compare [EXP-0012](EXP-0012-precision-of-the-paths.md)). | 2026-12-21 |
| [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) | Qwen4 with experts on the CPU, sparse QSA prompt reading, the Qwen4 draft layer (#3083). #3132 (merged 2026-12-10) fixes its CUDA build on Windows. In #3095 its author measured a CPU share of 1.0 with a periodic refresh of the GPU cache 10% faster than a promotion on each miss (39.5 against 37.7 tok/s) [C]. On 2026-12-21: no release. #3166: on Windows, one `PrefetchVirtualMemory` call asks for all n-gram table rows of a step: a cold prompt 500 to 800 tok/s on an RTX 3060 [C]. #3154: tokens for each round with the Qwen4 draft layer (3 drafts, greedy, CPU): code 2.95, extraction 3.15, a story 1.88 [C]. | 2026-12-21 |
| [RustingStrata](https://github.com/RustingStudio/RustingStrata) | A Rust port of Strata (its own license). Compared in [EXP-0001](EXP-0001-engine-comparison.md). Versions 1.5.0 to 1.7.0: work stealing and one dispatch for each layer in the CPU expert path. 1.8.0 and 1.8.1 (2026-12-08): a 3-bit KV cache (`--kv turbo3`), a prompt buffer that borrows the coldest expert slots, the DFlash2 selector on the GPU. 1.8.2 (2026-12-09): at most 3 drafts when experts are offloaded; the draft layer pauses when the acceptance falls. No Qwen4 numbers on an 8 GB card. 1.8.3 (2026-12-13): bit-exact AVX2 CPU expert kernels for Q4_K, Q5_K, Q6_K and IQ4_XS, and an AVX2 decode for several tokens [V: its release notes]. #424: the draft depth follows the recent acceptance (3, then 2, then 1): +10 to +21% with sampled thinking and a part of the experts off the GPU [C]. 1.8.4 to 1.8.7: other models and DFlash2. | 2026-12-21 |
| [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | A fork of Strata with an engine for more model families. poly.10 to poly.12: AVX2 IQ4_XS and Q4_K kernels with the same output bits; normal thread priority for the CPU expert workers on Windows; 2-bit cold experts (`--cold-q2-lut`, changes the output). poly.13 (2026-12-10) and poly.14 (2026-12-12): the DFlash2 and DMTP drafters, 8-row AVX2 and AVX-VNNI kernels for Q3_K and Q4_K. On an RTX 5060 Laptop 8 GB with Windows: UD-Q4_K_XL with DFlash2 90.1 tok/s; UD-IQ2_XS 108.8 tok/s with MTP and 189.8 tok/s with DFlash2 (code) [C]. On 2026-12-21: no release after poly.16. Issue #819 and pull request #875 (open): on a Windows laptop whose integrated GPU drives the display, the DXGI budget leaves about 1 GB of the dedicated GPU unused; a size from NVML gave 5.6 instead of 4.6 GB [C]. Our CUDA build sizes the expert cache from `cudaMemGetInfo`; only the HIP build uses the DXGI budget [V]. | 2026-12-21 |
| [Strata8GB](https://github.com/arnavprabhu/Strata8GB) | A Strata fork for an RTX 4070 Laptop 8 GB with Linux. It keeps most of the KV cache in RAM (`--kv-resident 16384`) and has 2,028 expert slots at 256K [C]. The source of upstream #8693. Fixes only up to 2026-12-13 (pool tests, the L3 prefetch quota, the VRAM reserve of the per-layer cache); no new numbers. Its notes (2026-12-19) compare draft layers on its RTX 4070 Laptop 8 GB with Linux at 256K: the draft layer of 2026-12-07 with Q8_0 experts and `--spec 3` wrote 100.0 tok/s (72.0% of the drafts accepted); with Q4_K experts, `--spec 4`, `STRATA_SPEC_COST=1` and no VRAM reserve 112.8 tok/s (65.7%, 1,974 expert slots); DFlash2 103.4 to 104.5 tok/s [C]. Our draft layer has Q2_0 experts ([EXP-0026](EXP-0026-draft-layer-precision.md)). | 2026-12-21 |
| [qwen4-35b-flash2](https://github.com/zgsndzq/qwen4-35b-flash2) | A Strata fork on Windows 11 (RTX 4060 Laptop 8 GB, 32 GB): GSQ-RCO IQ3_XXS, `--kv-resident 8192`, `--expert-cache-per-layer`, 91.5 tok/s write at 128K [C]. Its engine follows Strata `main` (2026-12-12). Lookup-draft settings `--lookup-max-t 16 --lookup-sizes 4,8,12,16 --lookup-chain 4`: code edits 128.9 to 200.3 tok/s, chat about the same [C]. Our engine has these options [V]. | 2026-12-13 |
| [Basalt](https://github.com/jesdga95/basalt) | A Strata fork (MIT) for Blackwell GPUs only, on Windows and Linux, with its own model files (Qwen4-35B-A3B NVFP4: 34.4 GB). 150 to 370 tok/s on 12 and 16 GB cards at 66K [C]. On an 8 GB RTX 5060 Laptop: 46.5 tok/s at 32K with its file, 58.8 tok/s at 262K with a 45.9 GB file that a user made [C]; a stall on cards with 32 SMs or fewer was fixed on 2026-12-08 (#1920). Its 0.7.2 computes every missed expert on the CPU ([papers.md](papers.md)). 0.7.3 (2026-12-10): 8 GB community results, for example an RTX 5050 Laptop (31 GB, Linux) at 119.7 tok/s in chat [C]. #2139: KV formats against BF16: `int8` KLD 0.0714, `k8v5` 0.0716, NVFP4 0.0786; CPU experts with 8-bit activations 0.0713, with 16-bit 0.0708 [C]. #2395: WDDM limits page-locked host memory to half of the RAM. #2422: expert slots for each layer by its miss rate, +8 to 19% (DeepSeek-V4.1) [C]. #2526 (open): AVX2 IQ kernels with fewer register spills, same bits. A try needs its 34 GB file (D-012); the SSD would then have about 15% free (2026-12-13). 0.8.0 to 0.10.0 (2026-12-15 to 2026-12-19): a draft vocabulary of 24K tokens for the draft layer (#2194: a pass of the draft head 61 instead of 96 µs on an RTX 5080, the same greedy output) [C]; on Windows the page-locked expert copy is at most 45% of the RAM (0.9.0) [C]. RTX 5060 Laptop results with Linux, its NVFP4 pack and 66K: 122 to 144 tok/s, with no experts on the SSD [C]. Open: #2685 (the CPU starts an expert when its read ends: +6% cold and +19% warm on an RTX 5090 [C]) and #3817 (on Windows, one `PrefetchVirtualMemory` call for all queued expert ranges: −3.5% time for each window [C]). | 2026-12-21 |
| [fastllm](https://github.com/ztxz16/fastllm) | Active on Qwen4 from 2026-12-11: an expert in VRAM gives up its RAM copy ("expert exchange"), and each layer splits its work between the CPU, the GPU and PCIe from measured times. Our engine has the exchange (`exchange_cache_complement`) [V]; the measured split is the Apto idea ([papers.md](papers.md)). On 2026-12-18: graph reuse and an adaptive width for the draft layer only. | 2026-12-21 |
| New Qwen4 laptop projects | [Qwen4-35B-A3B-5070Laptop](https://github.com/StarryFirefly-Armillary/Qwen4-35B-A3B-5070Laptop) (Strata 0.1.79 in WSL2, RTX 5070 Laptop 8 GB, 31.4 GB): 120 tok/s in short chats at 262K and 136 tok/s at 32K, with DFlash2 (232 MiB of VRAM, 69 to 92% acceptance) and all experts in RAM (26 GB for WSL) [C]. [qwen4-ad107-forge](https://github.com/nethangabrielb/qwen4-ad107-forge) (6 GB GPU, 16 GB RAM, Windows): `k8v4` in RAM faster than `int8`; a WDDM stall of 60 s when CUDA work starts while a graph waits on a host flag [C]. [qwen4-laptop](https://github.com/leviaai/qwen4-laptop): experts from the SSD, a pre-release, no numbers. | 2026-12-13 |
| Reads of experts from the SSD (survey of 2026-12-19) | llama.cpp [#33698](https://github.com/ggml-org/llama.cpp/pull/33698) (merged 2026-12-06): 8 threads read 2 MiB pieces into 32 page-locked slots, unbuffered and overlapped on Windows, when the mapped experts are larger than 1.2 times the free RAM; write 13.6 to 15.2 tok/s on a 32 GB PC [C]. llama.cpp issue [#34233](https://github.com/ggml-org/llama.cpp/issues/34233): the next layer's router predicts the experts on the SSD; 6 predictions for each token paid (+6%), 10 lost [C]. PolyStrata [poly.16](https://github.com/simplexai-labs/PolyStrata/releases): read-ahead of the next layer during prompt reading, 3.65 times at 16K [C], but slower on a 48 GB PC (its #866) [C]. Basalt [#173](https://github.com/jesdga95/basalt/pull/173): cached overlapped reads instead of unbuffered reads [C]. Strata-xeno issues [#64](https://github.com/xenodeve/Strata-xeno/issues/64) (a spinning pool slowed the NVMe reads) and [#81](https://github.com/xenodeve/Strata-xeno/issues/81) (for one or two experts: read 0.78 ms, copy 0.47 ms) [C]. | 2026-12-19 |
| Windows file reads (facts, 2026-12-19) | `PrefetchVirtualMemory` puts the pages in RAM, not in the working set; Microsoft does not say if the call waits for the reads, and each page still takes a soft fault at its first use ([Windows-Dev-Performance #108](https://github.com/microsoft/Windows-Dev-Performance/issues/108)) [C]. While another handle reads a file through the cache or a mapping, NTFS sends unbuffered reads of that file through the slow path ([BypassIO](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/bypassio)) [C]. Threads that share one synchronous handle read one after the other: use one handle for each thread (llama.cpp [#26542](https://github.com/ggml-org/llama.cpp/pull/26542)) [C]. IoRing gave no gain over completion ports in two projects [C]. A thread without an explicit QoS can get EcoQoS, and Windows trims pages of low memory priority first ([SetThreadInformation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadinformation)); Basalt 0.9.0 fixed a low memory priority of its engine [C]. | 2026-12-19 |
