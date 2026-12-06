# EXP-0008: VagaStrata and llama.cpp, measured in a balanced order

- **Date:** 2026-12-04
- **Status:** done
- **Question:** How do VagaStrata 2026.12.1 and llama.cpp compare on the same model, the same prompt and the same
  laptop, measured with one tool in a balanced order?
- **Result:** VagaStrata writes 31% faster (42.2 against 32.3 tok/s) and reads a 4,096-token prompt 4.2 times
  faster (707 against 170 tok/s). It uses 1.4 GiB less RAM.

## Setup

- **Hardware:** RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.
- **Model:** Qwen4-35B-A3B UD-IQ4_XS (the same two files for both engines).
- **A, VagaStrata 2026.12.1:** the daily run config: 256K context, int8 KV cache, draft layer on
  (`STRATA_MTP_KEEP=1`), `--resident-experts --pool-affinity p-cores --vram-reserve-mib 300 --spec 2`.
- **B, llama.cpp b12974:** `llama-server`, 256K context, `q8_0` K and V cache, `--fit off --n-gpu-layers all
  --n-cpu-moe 39 --load-mode mmap --lazy-mode on --flash-attn on --batch-size 2048 --ubatch-size 512 --threads 6
  --cache-ram 0`.
- **Free RAM at start:** about 20.5 GiB. **Commit limit:** 35.5 GB.

## Method

```bat
python vaga/bench_ab.py --a "--config <vaga 256K config> --label vagastrata-2026.12.1-256k"
                         --b "--config <llama 256K config> --label llama-b12974-256k" --runs 3 --prompt-tokens 4096 --pair prompt
```

- Order A, B, B, A, A, B. Each run starts at a GPU temperature of 55 C or lower.
- 128 greedy tokens after the 4,096-token prompt of `vaga/bench/prompt.txt`. llama.cpp runs with `ignore_eos`
  and no prompt cache, so each run reads the whole prompt.
- Raw data: [`data/bench.jsonl`](data/bench.jsonl), the labels above.

## Results [V]

| Run | Engine | Write (tok/s) | Read (tok/s) | Drafts accepted | GPU start to peak | Mean SM clock |
|---:|---|---:|---:|---:|---|---:|
| 1 | VagaStrata | 38.1 | 707 | 74% | 47 to 57 C | 1,126 MHz |
| 2 | llama.cpp | 32.3 | 170 | - | 51 to 56 C | 859 MHz |
| 3 | llama.cpp | 34.0 | 173 | - | 51 to 57 C | 941 MHz |
| 4 | VagaStrata | 42.2 | 697 | 60% | 52 to 60 C | 1,138 MHz |
| 5 | VagaStrata | 45.7 | 798 | 64% | 53 to 61 C | 1,076 MHz |
| 6 | llama.cpp | 31.5 | 167 | - | 53 to 58 C | 824 MHz |

- Peak VRAM: VagaStrata 7.45 GB, llama.cpp 7.32 GB. Peak engine RAM: VagaStrata 16.9 GiB, llama.cpp 18.3 GiB.
- **llama.cpp gives the same output in all three runs. VagaStrata gives a different output in each run**
  (see [EXP-0005](EXP-0005-sync-0.2.27.md)). The two engines differ from token 8.
- The mean SM clock stays near 1 GHz in both engines: the GPU waits for other work most of the time.

## Conclusion

- VagaStrata stays clearly ahead of llama.cpp on this laptop for this model: +31% write speed, 4.2 times the read
  speed of a 4K prompt.
- llama.cpp read the 4K prompt at about 300 tok/s in an earlier session ([EXP-0001](EXP-0001-engine-comparison.md)),
  and at 170 tok/s here. We do not know the cause. The comparison in this file is fair: same session, balanced order.
- The output of VagaStrata changes from run to run; llama.cpp's does not. Find the cause (a Next item).

## Next step

- Find out why the VagaStrata output changes between runs (for example the order of the CPU expert sums).
- Repeat this comparison with a newer llama.cpp build (llama.cpp #33682 changes its long-context write speed).
