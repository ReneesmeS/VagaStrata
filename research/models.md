# Models

This page lists the model files that we use with this fork. Each file is downloaded one time
(decision [D-012](../docs/DECISIONS.md)). Before a download, look here. Folders are placeholders.

## Downloaded files

| Model | File | Bytes | SHA-256 | Source | Used by | Since |
|---|---|---:|---|---|---|---|
| Qwen4-35B-A3B UD-IQ4_XS | `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` (the model) | 20,516,282,464 | `9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832` | `unsloth/Qwen4-35B-A3B-GGUF` at revision `9bf175881f72` (the draft layer of 2026-12-07; until 2026-12-08: revision `85a51187d937`, SHA-256 `513d029c...120c`) | VagaStrata, llama.cpp | 2026-12-04 |
| Qwen4-35B-A3B UD-IQ4_XS | `Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf` (the n-gram table) | 11,520,258,240 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` | same | VagaStrata, llama.cpp | 2026-12-04 |
| Qwen4-35B-A3B picture encoder | `mmproj-F16.gguf` (vision tower and projector, `qwen3vl_merger`) | 899,283,200 | `3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6` | same, revision `85a51187d937` | `vagastrata-vision.exe` ([EXP-0014](EXP-0014-pictures.md)) | 2026-12-05 |
| Qwen4-35B-A3B DFlash2 drafter | `model.safetensors` (and `config.json`) | 790,326,352 | `50dd263ecee4e8e8ec26c1a7c3d3b9630450305483c35cad2f4b60cb7ad3dc9d` | `RadixArk/Qwen4-35B-A3B-Dflash2` at revision `e2d573467f83` (Apache-2.0) | the DFlash2 pack ([EXP-0030](EXP-0030-dflash2.md)) | 2026-12-22 |

Shard 2 is the same file for all Unsloth quants of Qwen4-35B-A3B. A second quant needs only its shard 1.

On 2026-12-08, Unsloth's `MTP/graft_mtp.py` brought shard 1 to revision `9bf175881f72` in place. It read only the draft layer (`blk.40`, 0.59 GB) from Hugging Face, checked the SHA-256 of the old and the new file, and wrote only that range. The other tensors did not change ([EXP-0020](EXP-0020-draft-layer-1207.md)).

## Files made on this machine

These files come from shard 1. A new build can usually read them. Make them again only if the engine refuses them.

| File | Size | Made with |
|---|---|---|
| Pack index (`<pack>/`) | about 0.8 GB | `terminal/tools/iq_pack.py --skip-experts --compat-bf16` |
| Draft layer of 2026-12-04 (`<pack>/mtp-rt`); deleted on 2026-12-22, the layer of 2026-12-07 replaces it | about 0.3 GB | `terminal/tools/mtp_rt_q4.py` |
| Draft layer of 2026-12-07 (`<pack>/mtp-rt-1207`) | about 0.3 GB | `terminal/tools/mtp_rt_q4.py` on shard 1 at revision `9bf175881f72` |
| Draft layer of 2026-12-07 with IQ4_NL experts (`<pack>/mtp-rt-1207-iq4nl`) | about 0.5 GB | `terminal/tools/qwen4_mtp_rt.py --experts iq4_nl` on shard 1 ([EXP-0026](EXP-0026-draft-layer-precision.md): no gain); deleted on 2026-12-22 |
| Pack of the DFlash2 drafter (`dflash2-q4.pack`) | 0.22 GB | `terminal/tools/dflash2_pack.py --q4_0 --q4_0-selector` |
| Expert profile (`<pack>/expert-profile*.bin`) | under 1 MB | `terminal/tools/make_profile.py --no-base --n-layer 40 --n-expert 256` |
| Traced expert profile (`<pack>/expert-profile-traced.bin`) | 80 KB | 14 prompts of `tools/bench/profile_corpus.json` ([EXP-0009](EXP-0009-expert-profile.md)); not in the run config |

## Files that we did not get

| File | Size | Why not |
|---|---|---|
| Upstream's 40-block trunk copy of shard 1 | about 20 GB | Our engine reads the merged tensors in place ([D-004](../docs/DECISIONS.md)). |
| Q8_0 n-gram table | 21.8 GB | Only a small quality gain (mean KLD 0.0375 to 0.0352 on UD-Q4_K_XL, Unsloth's numbers) for 10 GB more disk. |
| DFlash2 drafter GGUFs of Unsloth (`MTP/dflash-*-Q8_0`, `-Q4_K_M`, 2026-12-09) | 411 MiB, 229 MiB | Our engine reads its own pack, made from the original file (above). |
