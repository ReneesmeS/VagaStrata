# Papers and outside work

This page lists papers, pull requests and releases that can make this fork faster or better.
One row for each item. Update the status when we read, try, port or reject an item.

- **Status:** `new` (not read), `watch`, `try` (worth a test here), `tried` (see the experiment), `ported`, `rejected`.
- **Tag:** **[V]** we read it on the primary source or measured it, **[C]** the authors' numbers, not reproduced.
- Last full scan: 2026-12-04.

## Expert offload, caching and prefetch

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [KEEP, arXiv 2611.36547](https://arxiv.org/abs/2611.36547) (ISTA-DASLab) | 2026-11-26 | Chooses a subset of experts for each request from the prompt's routing. At least 99% of dense accuracy at 50% sparsity, also on Qwen3.6-35B-A3B. Up to 3x write speed (RTX 5090, RTX 3090). | Half the working set means twice the cache coverage. Changes the output. Code not released yet. | watch | [V][C] |
| [PDScope, arXiv 2610.39216](https://arxiv.org/abs/2610.39216) (PPoPP '27) | 2026-10-29 | Small predictors (1 to 4 MB) of the next layer's experts; top-6 hit rate 94 to 97% on Qwen3-30B-A3B. Up to 2.9x write speed against KTransformers (RTX 3090, A100). Code is public. | Prefetch predicted misses over PCIe during the previous layer. | watch | [V][C] |
| [Tideway, arXiv 2611.14848](https://arxiv.org/abs/2611.14848) | 2026-11-10 | One VRAM and RAM pool with separate layouts for prompt reading and writing. 1.61x write speed, 2.40x first-token time (RTX 5090, RAM limited to 16 to 128 GiB). | Idea: keep reusable experts in RAM while a prompt is read. | watch | [V][C] |
| [FreeToken, arXiv 2608.16157](https://arxiv.org/abs/2608.16157) | 2026-08 | Streams the next layer's experts during the current layer, in 8K-token chunks. Sends a share of misses to the GPU by the PCIe/RAM bandwidth ratio. 39.3 tok/s, 1.8x the best baseline, Qwen3.6-35B-A3B on an RTX 4060 Laptop 8 GB. | The closest hardware to ours. | watch | [V][C] |
| [Ostinato, arXiv 2611.11533](https://arxiv.org/abs/2611.11533) | 2026-11 | Per-layer quotas send 12 to 55% more routes to cold experts. | Cache policy idea. | new | [C] |
| CECAR, arXiv 2611.20119 | 2026-11 | Keeps expert ranks 1 to 4, and skips only non-resident ranks 5 to 8. | A safer form of expert skipping. Changes the output. | new | [C] |
| [llama.cpp #31233](https://github.com/ggml-org/llama.cpp/pull/31233), ClassLRU expert cache (merged) | 2026-11-06 | Evicts by decaying use counts in 8 classes: +6 to 7% warm write speed against SLRU; hit rate 86.5 to 87.6% (optimum 93.8%). | An eviction score for the adaptive expert tier. | watch | [V][C] |
| [Strata #7676](https://github.com/Niko1221/Strata/pull/7676), cap new CPU experts for each draft row | 2026-12-02 | CPU experts took 22 to 34 ms of each 41 to 63 ms verify window (RX 7900 XT 20 GB). With the cap: +28% cold write speed at 3K, +12% at 32K. | Same limit as ours. Changes the output. Tested on AMD only. | watch | [V][C] |
| [Strata #6089](https://github.com/Niko1221/Strata/pull/6089), expert cache shrink under WDDM (closed) | 2026-11 | The cache shrinks by 1 GiB or more when WDDM reports less than 16 MiB free. | The shrink did not occur in our server log (0 times). | rejected | [V] |
| [llama.cpp #30966](https://github.com/ggml-org/llama.cpp/pull/30966), expert cache with a CPU share | 2026 | 35 to 61 tok/s on an 8 GB RTX 3070. | Tried in llama.cpp on this laptop: no gain. | tried | [V] |

## Draft layer (MTP) and speculative decoding

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [Strata #7812](https://github.com/Niko1221/Strata/pull/7812), batched 256/8 router on CUDA | 2026-12-04 | Router 3.40 to 0.44 ms at T=6; write speed with the draft layer 303 to 385 tok/s; same output (RTX 5090). The author expects 1.5 to 3 ms saved for each window when CPU experts are the limit. | Uses `--native`, as we do. | try | [V][C] |
| [Strata #7786](https://github.com/Niko1221/Strata/pull/7786), draft layer with IQ4_NL experts | 2026-12-04 | 63 to 69% of drafts accepted (RTX 5070 Ti Laptop 12 GB, 32 GB RAM, Windows 11, UD-IQ4_XS). | Our draft layer has Q2_0 experts. Compare; it costs about 0.25 GB more VRAM. | try | [V][C] |
| [llama.cpp #33723](https://github.com/ggml-org/llama.cpp/issues/33723), MTP head norm | 2026-12-04 | One global norm over the 8,192 values beats a norm for each stream: 2.73 to 3.00 tokens for each round (BF16). | Our default `--mtp-hnorm pooled` is the global form. Keep it. | watch | [V][C] |
| [llama.cpp #33702](https://github.com/ggml-org/llama.cpp/pull/33702) (open) | 2026-12-04 | The MTP head made prompt reading 9 to 10% slower. | Our 128K read speed fell from 1,392 to 1,170 tok/s with the draft layer. Profile our MTP prompt pass. | watch | [V][C] |
| [ik_llama.cpp #3083](https://github.com/ikawrakow/ik_llama.cpp/pull/3083), Qwen4 MTP | 2026-12 | 41.9 to 47.2 tok/s on an RTX 4070 with experts on the CPU. | Reference for MTP with offloaded experts. | watch | [C] |

## KV cache and long prompts

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| NVFP4 KV cache: [vLLM Qwen4 recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B), [FlashInfer releases](https://flashinfer.ai/releases/) | 2026-11-26 to 12-04 | The recipe says Qwen4 was trained for a native NVFP4 KV cache (the model card does not say this). FlashInfer 0.7.6: stable sparse QSA attention; NVFP4 KV on sm_120 needs `backend="cake"`. | NVFP4 at 256K would take about the VRAM of int8 at 128K. Try our `q4_0` and `k8v4` KV first. | watch | [V][C] |
| [llama.cpp #33682](https://github.com/ggml-org/llama.cpp/pull/33682) (open) | 2026-12-04 | A `q8_0` KV cache fell back to a dense write kernel; the sparse path gives 67.9 to 121.9 tok/s at 128K (RTX 5090 Laptop, IQ4_XS). | Our llama.cpp baseline (b12974) may be low. Measure it again on a newer build. | try | [V][C] |
| [llama.cpp #28770](https://github.com/ggml-org/llama.cpp/pull/28770), sparse QSA prompt reading | 2026 | 1.26x read speed at 100K. | Long-prompt idea. | watch | [V][C] |
| [llama.cpp #33007](https://github.com/ggml-org/llama.cpp/pull/33007), QSA attention through row lists | 2026 | Keeps the write speed up at long depth. | Long-context write speed. | watch | [C] |

## Quantization and quality

| Item | Date | Claim (hardware) | For this laptop | Status | Tag |
|---|---|---|---|---|---|
| [llama.cpp #33685](https://github.com/ggml-org/llama.cpp/pull/33685) (open), keep small Qwen4 tensors at high precision | 2026-12-04 | `ssm_alpha/beta` and `ple_conv1d` unquantized, `hc_*` at Q8_0 or better: Q4_K_M mean KLD 0.1025 to 0.0944. | Check these tensor types in our GGUF. Our pack can store them at higher precision. | try | [V][C] |
| [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4), n-gram table precision | 2026-12-03 | Q8_0 n-gram table (21.8 GB) against IQ4_NL (11.5 GB): mean KLD 0.0375 to 0.0352 (UD-Q4_K_XL). BF16 is no better than Q8_0. | Quality only, and +10 GB of disk. | watch | [V][C] |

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
