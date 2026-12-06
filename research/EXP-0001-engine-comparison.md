# EXP-0001: Engine comparison for Qwen4-35B-A3B on the test laptop

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Which engine runs Qwen4-35B-A3B fastest on an 8 GB laptop GPU with 32 GB of RAM?
- **Result:** Strata (this fork, before the v0.2.27 sync) had the highest write speed and the highest read speed
  for long prompts. RustingStrata read short prompts faster at 256K context.

## Setup

- **Hardware:** RTX 5060 Laptop GPU 8 GB (sm_120), Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.
- **Model:** Unsloth Qwen4-35B-A3B UD-IQ4_XS GGUF (Hugging Face revision `85a51187d937`), two shards:
  shard 1 (20.5 GB) is the model, shard 2 (11.5 GB) is the n-gram table.
- **Engines:**
  - llama.cpp b12974, 8-bit KV cache (`q8_0`), `--fit off`, experts on the CPU (`--n-cpu-moe`).
  - RustingStrata, built from its PR #190 with a local patch for reasoning effort. Draft layer not tested.
  - Strata v0.2.25 with upstream PR #7790 (Qwen4) and PR #7835 (QSA fix), shape `q4_35b`, CUDA 13.0.2, sm_120.
- **Strata settings:** `--resident-experts --pool-affinity p-cores --vram-reserve-mib 300 --spec 2`, int8 KV cache.

## Method

- One-shot runs with prompts of 512 and 4,096 tokens of plain prose, 128 greedy tokens, single runs.
- A long-prompt test through each server: about 117,000 tokens with a hidden fact to find.

## Results

Write and read speeds in tokens per second, 4,096-token prompt [V]:

| Engine | Context | Draft layer | Write | Read |
|---|---|---|---:|---:|
| llama.cpp | 256K | off | 34.5 | about 260 to 300 |
| llama.cpp | 128K | off | 35 | about 700 |
| RustingStrata | 256K | off | 41.6 | 979 |
| RustingStrata | 128K | off | 47.5 | 962 |
| Strata | 256K | off | 29.8 | 452 |
| Strata | 256K | on | 45.1 | 634 |
| Strata | 256K, `q4_0` KV | on | 45.3 | 680 |
| Strata | 128K | off | 33.3 | 1,392 |
| Strata | 128K | on | 50.2 | 1,170 |

Long prompt through the server [V]:

| Engine | Prompt | Read time | Read speed | Next turn | Peak RAM |
|---|---:|---:|---:|---|---:|
| llama.cpp (256K) | 116,583 | 7.5 min | 259 tok/s | cache reused | 21.3 GB |
| RustingStrata (256K) | 116,583 | 4.6 min | 421 tok/s | cache reused, 7.8 s | 18.7 GB |
| Strata (256K) | 117,275 | 126 s | 931 tok/s | cache reused, 5.5 s | about 17 GB |

Build cost [V]:

| Engine | Full build | Change to one file | Build folder |
|---|---|---|---|
| Strata (one shape, sm_120) | about 5 min | about 30 s | 440 MB |
| RustingStrata | 7.5 min | 7.5 min (one crate, LTO) | 6.1 GiB |

## Conclusion

- Strata was the best base for this fork (decision [D-001](../docs/DECISIONS.md)).
- The draft layer (MTP) gave Strata +51% write speed at 256K (29.8 to 45.1 tok/s).
- The comparison is not complete: the RustingStrata draft layer was not tested.

## Next step

- Repeat the comparison with the newer builds and the benchmark protocol of [BENCHMARK.md](../docs/BENCHMARK.md).
