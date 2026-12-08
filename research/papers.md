# Papers and outside work

This page lists papers, pull requests and releases that can make this fork faster or better.
One row for each item. Update the status when we read, try, port or reject an item.

- **Status:** `new` (not read), `watch`, `try` (worth a test here), `tried` (see the experiment), `ported`, `rejected`.
- **Tag:** **[V]** we read it on the primary source or measured it, **[C]** the authors' numbers, not reproduced.
- Last full scan: 2026-12-08.

## Expert offload, caching and prefetch

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [KEEP, arXiv 2611.36547](https://arxiv.org/abs/2611.36547) (ISTA-DASLab) | 2026-11-26 | Chooses a subset of experts for each request from the prompt's routing. At least 99% of dense accuracy at 50% sparsity, also on Qwen3.6-35B-A3B. Up to 3x write speed (RTX 5090, RTX 3090). | Half the working set means twice the cache coverage. Changes the output. Code not released yet (2026-12-08: the repository holds only a README). | watch | [V][C] |
| [PDScope, arXiv 2610.39216](https://arxiv.org/abs/2610.39216) (PPoPP '27) | 2026-10-29 | Small predictors (1 to 4 MB) of the next layer's experts; top-6 hit rate 94 to 97% on Qwen3-30B-A3B. Up to 2.9x write speed against KTransformers (RTX 3090, A100). Code is public. | Prefetch predicted misses over PCIe during the previous layer. | watch | [V][C] |
| [Tideway, arXiv 2611.14848](https://arxiv.org/abs/2611.14848) | 2026-11-10 | One VRAM and RAM pool with separate layouts for prompt reading and writing. 1.61x write speed, 2.40x first-token time (RTX 5090, RAM limited to 16 to 128 GiB). | Idea: keep reusable experts in RAM while a prompt is read. | watch | [V][C] |
| [FreeToken, arXiv 2608.16157](https://arxiv.org/abs/2608.16157) | 2026-08 | Streams the next layer's experts during the current layer, in 8K-token chunks. Sends a share of misses to the GPU by the PCIe/RAM bandwidth ratio. 39.3 tok/s, 1.8x the best baseline, Qwen3.6-35B-A3B on an RTX 4060 Laptop 8 GB. | The closest hardware to ours. | watch | [V][C] |
| [Ostinato, arXiv 2611.11533](https://arxiv.org/abs/2611.11533) | 2026-11 | Per-layer quotas send 12 to 55% more routes to cold experts. | Cache policy idea. | new | [C] |
| CECAR, arXiv 2611.20119 | 2026-11 | Keeps expert ranks 1 to 4, and skips only non-resident ranks 5 to 8. | A safer form of expert skipping. Changes the output. | new | [C] |
| [llama.cpp #31233](https://github.com/ggml-org/llama.cpp/pull/31233), ClassLRU expert cache (merged) | 2026-11-06 | Evicts by decaying use counts in 8 classes: +6 to 7% warm write speed against SLRU; hit rate 86.5 to 87.6% (optimum 93.8%). | An eviction score for the adaptive expert tier. | watch | [V][C] |
| [Strata #7676](https://github.com/Niko1221/Strata/pull/7676), cap new CPU experts for each draft row | 2026-12-02 | CPU experts took 22 to 34 ms of each 41 to 63 ms verify window (RX 7900 XT 20 GB). With the cap: +28% cold write speed at 3K, +12% at 32K. | Same limit as ours. Changes the output. Tested on AMD only. | watch | [V][C] |
| [Strata #6089](https://github.com/Niko1221/Strata/pull/6089), expert cache shrink under WDDM (closed) | 2026-11 | The cache shrinks by 1 GiB or more when WDDM reports less than 16 MiB free. | The shrink did not occur in our server log (0 times). | rejected | [V] |
| [llama.cpp #30966](https://github.com/ggml-org/llama.cpp/pull/30966), expert cache with a CPU share | 2026 | 35 to 61 tok/s on an 8 GB RTX 3070. | Tried in llama.cpp on this laptop: no gain. | tried | [V] |
| [llama.cpp #33774](https://github.com/ggml-org/llama.cpp/pull/33774) (open) | 2026-12-05 | Keeps the main KV cache in page-locked RAM and copies only the selected rows of each QSA layer into a 2 MiB VRAM buffer for each token. 256K `q8_0` fits next to a 3,800 MiB expert cache: 54.7 tok/s write (RTX 5070 Laptop 8 GB, Windows 11, 32 GB, UD-Q2_K_XL). | Our engine has KV streaming (`--kv-resident`): [EXP-0019](EXP-0019-kv-in-ram.md). | tried | [V][C] |
| [PolyStrata #576](https://github.com/simplexai-labs/PolyStrata/pull/576), `--cold-q2-lut` | 2026-12-08 | The cold experts in RAM as 2-bit lookup tables (T-MAC): write 49.9 to 65.8 tok/s, cold experts 14.08 to 8.06 GiB, a 140-item test 92.0% against 91.9% (RTX 5060 Laptop 8 GB, Core Ultra 7 255HX, 32 GB, Windows 11, UD-IQ4_XS, 128K). | Our GPU class. Changes the output: it needs the yardstick. | watch | [V][C] |
| [ik_llama.cpp #3095](https://github.com/ikawrakow/ik_llama.cpp/pull/3095) (open) | 2026-12-04 | Copies to the GPU at full rate make the CPU experts 33 to 43% slower. A pause of the copies while the CPU experts run gave +3.8% write speed (RTX 6000D, 8-channel Threadripper PRO). | Our PCIe stream and the CPU expert pool share two DDR5 channels. | try | [V][C] |
| [ik_llama.cpp #3060](https://github.com/ikawrakow/ik_llama.cpp/pull/3060) (merged) | 2026-12-05 | The GPU-cached and the CPU experts of one layer run at the same time: +2.5 to 6.3%. | The overlap item of the research list. | watch | [C] |
| [llama.cpp #33612](https://github.com/ggml-org/llama.cpp/pull/33612), [#33966](https://github.com/ggml-org/llama.cpp/pull/33966) (merged) | 2026-12-07 | Windows: the mapped experts of the MoE cache are page-locked in place (at most RAM/2 − 4 GiB): +40% write speed (RTX 5090, Qwen3.8-Flash-Next). | The next llama.cpp reference is faster. | watch | [C] |
| [llama.cpp #33473](https://github.com/ggml-org/llama.cpp/pull/33473) (open) | 2026-12 | The idle prompt buffer holds experts while the engine writes: +12% (RTX 5090). | Our prompt path does the opposite: it borrows expert slots. | watch | [C] |

## CPU expert kernels

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [Strata #8693](https://github.com/Niko1221/Strata/pull/8693) (open) | 2026-12-07 | AVX2 scales in registers (same bits), work stealing with L3 prefetch on P- and E-cores, reuse of prefetched n-gram rows: write +21% (RTX 4070 Laptop 8 GB, i9-13900H, Linux, with DFlash2). | Its AVX2, pool and n-gram parts apply to our tree. | try | [V][C] |
| [llama.cpp #33343](https://github.com/ggml-org/llama.cpp/pull/33343), [#23309](https://github.com/ggml-org/llama.cpp/pull/23309) (open) | 2026-12 | AVX-VNNI in the Q4_K kernels, same bits: read +36% (i7-13700); write +12.5% on P-cores, +23.4% on E-cores. | Our down projections are Q4_K, and the CPU computes most experts. | try | [C] |
| [PolyStrata #468](https://github.com/simplexai-labs/PolyStrata/pull/468), [#487](https://github.com/simplexai-labs/PolyStrata/pull/487) | 2026-12-06 | AVX2 IQ4_XS and Q4_K kernels, same bits: 1.6 to 1.8 times faster for each core with rows of 2 to 4 tokens (i9-12900H); +1 to 2% in their engine, where RAM bandwidth is the limit. | The same file path as ours (`engine/src/quant/x86/dot_avx2.cpp`). | try | [C] |
| [arXiv 2612.10247](https://arxiv.org/abs/2612.10247) | 2026-12-07 | When the CPU waits, the uncore clock falls (2.2 to 1.4 GHz). A finer task split with the same bits and light DRAM traffic from idle cores: 277 to 166 µs for each layer, 1.42 to 1.58 times for each token (Arc Pro B60, 2 Xeon 6980P, Qwen3-30B-A3B). Code: ktransformers PR 2251. | Check the task split of our pool and the ring clock of the 251HX. | try | [V][C] |

## Draft layer (MTP) and speculative decoding

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [Strata #7812](https://github.com/Niko1221/Strata/pull/7812), batched 256/8 router on CUDA | 2026-12-04 | Router 3.40 to 0.44 ms at T=6; write speed with the draft layer 303 to 385 tok/s; same output (RTX 5090). The author expects 1.5 to 3 ms saved for each window when CPU experts are the limit. | Uses `--native`, as we do. | try | [V][C] |
| [Strata #7786](https://github.com/Niko1221/Strata/pull/7786), draft layer with IQ4_NL experts | 2026-12-04 | 63 to 69% of drafts accepted (RTX 5070 Ti Laptop 12 GB, 32 GB RAM, Windows 11, UD-IQ4_XS). | Our draft layer has Q2_0 experts. Compare; it costs about 0.25 GB more VRAM. | try | [V][C] |
| [llama.cpp #33723](https://github.com/ggml-org/llama.cpp/issues/33723), MTP head norm (closed by [#33778](https://github.com/ggml-org/llama.cpp/pull/33778), merged) | 2026-12-05 | One RMS norm over the 8,192 values beats a norm for each stream: acceptance at draft depth 3 from 66.8 to 73.2% on code (Q4_K_M). | Our default `--mtp-hnorm pooled` is the global form. Keep it. | watch | [V][C] |
| [llama.cpp #33702](https://github.com/ggml-org/llama.cpp/pull/33702) (merged, b13004) | 2026-12-05 | The MTP head made prompt reading 9 to 10% slower; the fix leaves 6.9 to 7.3% (DGX Spark). | Our 128K read speed fell from 1,392 to 1,170 tok/s with the draft layer. Profile our MTP prompt pass. | watch | [V][C] |
| [ik_llama.cpp #3083](https://github.com/ikawrakow/ik_llama.cpp/pull/3083), Qwen4 MTP | 2026-12 | 41.9 to 47.2 tok/s on an RTX 4070 with experts on the CPU. | Reference for MTP with offloaded experts. | watch | [C] |
| Qwen's draft layer of 2026-12-07 ([Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) revision `e45bb952`; [Unsloth's `MTP/` files](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/MTP)) | 2026-12-07 | New weights of the draft layer; the main weights do not change. The acceptance of draft tokens 2 and 3 rises: 0.87 / 0.49 / 0.16 to 0.85 / 0.68 / 0.54, mean accepted length 2.51 to 3.07 (B200, UD-Q4_K_XL, Unsloth). +29% write speed on an RTX 4070 Laptop 8 GB (Strata8GB). | The output stays that of the main model. | tried ([EXP-0020](EXP-0020-draft-layer-1207.md)) | [V][C] |
| DFlash2 drafter ([RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2), 0.8 GB; opt-in in Strata v0.2.29) | 2026-12-07 | 1.05 to 1.27 times the write speed of the old draft layer on desktop GPUs; 57 to 110 tok/s on two 8 GB laptops with Linux or WSL2. | A large port. Compare it with the draft layer of 2026-12-07 first. | watch | [C] |
| [RIVET, arXiv 2612.01990](https://arxiv.org/abs/2612.01990) (AAAI 2027) | 2026-12-01 | Lossless self-speculation for MoE: the drafts use an expert subset that the router picks. Up to 1.55 times. | A draft that uses only the experts in VRAM [E]. | new | [V][C] |

## KV cache and long prompts

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| NVFP4 KV cache: [vLLM Qwen4 recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B), [FlashInfer releases](https://flashinfer.ai/releases/) | 2026-11-26 to 12-04 | The recipe says Qwen4 was trained for a native NVFP4 KV cache (the model card does not say this). FlashInfer 0.7.6: stable sparse QSA attention; NVFP4 KV on sm_120 needs `backend="cake"`. | NVFP4 at 256K would take about the VRAM of int8 at 128K. Try our `q4_0` and `k8v4` KV first. | watch | [V][C] |
| [llama.cpp #33682](https://github.com/ggml-org/llama.cpp/pull/33682) (merged 2026-12-07; first tag b13085) | 2026-12-04 | A `q8_0` KV cache fell back to a dense write kernel; the sparse path gives 67.9 to 121.9 tok/s at 128K (RTX 5090 Laptop, IQ4_XS). | Our llama.cpp baseline (b12974) may be low. Measure it again on a newer build. | try | [V][C] |
| [llama.cpp #28770](https://github.com/ggml-org/llama.cpp/pull/28770), sparse QSA prompt reading | 2026 | 1.26x read speed at 100K. | Long-prompt idea. | watch | [V][C] |
| [llama.cpp #33007](https://github.com/ggml-org/llama.cpp/pull/33007), QSA attention through row lists | 2026 | Keeps the write speed up at long depth. | Long-context write speed. | watch | [C] |
| [arXiv 2611.38968](https://arxiv.org/abs/2611.38968) | 2026-12-01 | Quantization after training of the KV cache and of the Gated DeltaNet state (Qwen3.5 0.8B to 9B): a 4-bit KV cache costs at most 0.03 nats; a 4-bit state costs about 1 nat, and an 8-bit state without error feedback drops GSM8K from 0.600 to 0.345. | Keep the GDN state exact. KV bits are cheap. | new | [V][C] |
| [SealKV, arXiv 2612.02036](https://arxiv.org/abs/2612.02036) | 2026-12-01 | A trellis-coded KV cache without calibration, "effectively lossless" at 3 bits or more; 2.81 times the write speed at 4 bits and 64K (vLLM). | A 4-bit KV cache frees VRAM or RAM at 256K. | new | [V][C] |
| [Strata #7983](https://github.com/Niko1221/Strata/pull/7983) (draft), NVFP4-G16 KV cache | 2026-12 | 1,056 to 576 bytes for each cell (in PolyStrata poly.12). | With the KV cache in RAM ([EXP-0019](EXP-0019-kv-in-ram.md)), the KV format matters less for VRAM. | watch | [C] |
| [llama.cpp #33946](https://github.com/ggml-org/llama.cpp/pull/33946) (draft) | 2026-12-07 | Reads a prompt one group of layers at a time, so that the experts in RAM go to the GPU one time for each batch: 707 to 5,282 tok/s read at 16K (RTX PRO 6000, Qwen3.5-35B-A3B Q8_0). | Our prompt path streams the experts once for each chunk. | watch | [C] |

## Quantization and quality

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [llama.cpp #33685](https://github.com/ggml-org/llama.cpp/pull/33685) (open), keep small Qwen4 tensors at high precision | 2026-12-04 | `ssm_alpha/beta` and `ple_conv1d` unquantized, `hc_*` at Q8_0 or better: Q4_K_M mean KLD 0.1025 to 0.0944. | Check these tensor types in our GGUF. Our pack can store them at higher precision. | try | [V][C] |
| [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4), n-gram table precision | 2026-12-03 | Q8_0 n-gram table (21.8 GB) against IQ4_NL (11.5 GB): mean KLD 0.0375 to 0.0352 (UD-Q4_K_XL). BF16 is no better than Q8_0. | Quality only, and +10 GB of disk. | watch | [V][C] |
| [GSQ-RCO GGUF builds](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) (ISTA-DASLab) | 2026-12-05 | Shard 1: IQ2_S 13.39 GB, Q2_K_XL 14.46 GB, IQ3_XXS 15.54 GB, IQ3_S 16.61 GB (UD-IQ4_XS: 20.52 GB). Task scores 95.3 / 96.0 / 100.2 / 98.4% of BF16, with the BF16 n-gram table. No KLD or perplexity from the authors. A community perplexity: UD-IQ4_XS 6.571, IQ3_S 6.637, IQ2_S 6.920. | Smaller experts fit better in RAM and VRAM. The files need IQ1, IQ2 and IQ3 kernels and the yardstick. | watch | [V][C] |
| [RTAQ, arXiv 2611.37751](https://arxiv.org/abs/2611.37751) | 2026-11-30 | Most errors of 2-bit MoE reasoning models are thinking that does not end; about 2% of the experts decide `</think>`. | Test low-bit files for this, not only with KL. | new | [V][C] |

## Read and not ranked

MLI (arXiv 2611.03768), ADIndex (arXiv 2611.12956), LinearSpec (arXiv 2612.02985), Strata #7861 and #7841
(GDN changes for wide batches): small gain at batch 1 or up to 256K, or they need training.

## Sources to watch

1. Strata pull requests: search `qwen4`, `sm_120`, `expert cache`. Qwen4 work is tracked in issue #7773.
2. llama.cpp: Qwen4 (`qwen4exp`) and `moe-cache` pull requests and issues.
3. FlashInfer release notes: sm_120 kernels.
4. vLLM recipes and the SGLang cookbook for Qwen4: reference numbers for the KV formats and MTP.
5. Unsloth model guides: KLD and top-1 agreement for each quant.
6. ISTA-DASLab on Hugging Face and GitHub (GPTQ, HIGGS, KEEP).
7. arXiv cs.DC and cs.LG: query "mixture-of-experts offload", sorted by date.
8. arXiv: query "Gated DeltaNet speculative" for drafters of hybrid models.
9. Qwen on Hugging Face: no Qwen4 technical report yet; the model card cites the Qwen3.8-Next report.
10. Strata forks for 8 GB GPUs: [Strata8GB](https://github.com/arnavprabhu/Strata8GB),
    [qwen4-35b-flash2](https://github.com/zgsndzq/qwen4-35b-flash2), PolyStrata, RustingStrata (see
    [upstream.md](upstream.md)).
