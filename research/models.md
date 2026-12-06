# Models

This page lists the model files that we use with this fork. Each file is downloaded one time
(decision [D-012](../docs/DECISIONS.md)). Before a download, look here. Folders are placeholders.

## Downloaded files

| Model | File | Bytes | SHA-256 | Source | Used by | Since |
|---|---|---:|---|---|---|---|
| Qwen4-35B-A3B UD-IQ4_XS | `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` (the model) | 20,516,282,464 | `513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c` | `unsloth/Qwen4-35B-A3B-GGUF` at revision `85a51187d937` | VagaStrata, llama.cpp | 2026-12-04 |
| Qwen4-35B-A3B UD-IQ4_XS | `Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf` (the n-gram table) | 11,520,258,240 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` | same | VagaStrata, llama.cpp | 2026-12-04 |
| Qwen4-35B-A3B picture encoder | `mmproj-F16.gguf` (vision tower and projector, `qwen3vl_merger`) | 899,283,200 | `3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6` | same, revision `85a51187d937` | `strata-vision` ([EXP-0014](EXP-0014-pictures.md)) | 2026-12-05 |

Shard 2 is the same file for all Unsloth quants of Qwen4-35B-A3B. A second quant needs only its shard 1.

## Files made on this machine

These files come from shard 1. A new build can usually read them. Make them again only if the engine refuses them.

| File | Size | Made with |
|---|---|---|
| Pack index (`<pack>/`) | about 0.8 GB | `terminal/tools/iq_pack.py --skip-experts --compat-bf16` |
| Draft layer (`<pack>/mtp-rt`) | about 0.3 GB | `terminal/tools/mtp_rt_q4.py` |
| Expert profile (`<pack>/expert-profile*.bin`) | under 1 MB | `terminal/tools/make_profile.py --no-base --n-layer 40 --n-expert 256` |
| Traced expert profile (`<pack>/expert-profile-traced.bin`) | 80 KB | 14 prompts of `tools/bench/profile_corpus.json` ([EXP-0009](EXP-0009-expert-profile.md)); not in the daily config |

## Files that we did not get

| File | Size | Why not |
|---|---|---|
| Upstream's 40-block trunk copy of shard 1 | about 20 GB | Our engine reads the merged tensors in place ([D-004](../docs/DECISIONS.md)). |
| Q8_0 n-gram table | 21.8 GB | Only a small quality gain (mean KLD 0.0375 to 0.0352 on UD-Q4_K_XL, Unsloth's numbers) for 10 GB more disk. |
