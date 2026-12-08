# EXP-0019: The KV cache in page-locked RAM at 256K

- **Date:** 2026-12-08
- **Status:** done. docs/RUN.md uses the result (decision D-020).
- **Question:** At 256K, the int8 KV cache takes the VRAM that the expert cache needs. Does a KV cache in page-locked
  RAM (`--kv-resident`) make the engine faster, as other 8 GB laptops report ([upstream.md](upstream.md): Strata8GB,
  qwen4-35b-flash2; llama.cpp #33774)?
- **Hypothesis:** The int8 KV cache (2.58 GiB at 256K) leaves the expert cache 67 slots and 10 to 14% hits. With most
  of the KV cache in RAM, the expert cache gets about 1,500 slots more, and the CPU computes fewer experts.
- **Result:** Yes. The expert cache grows from 67 to about 1,610 slots, and its hit rate from 7 to 14% to 60 to 75%.
  With `STRATA_FILE_RELEASE=1`, the server writes 13.8% faster and reads 32.7% faster (4K prompts); it reads 68%
  faster at 24K. KV streaming does not change the output. The server keeps 2.9 GiB less RAM free during a request.

## Setup

- VagaStrata `656ddf670` (2026.12.5 and the PDB fix), the program `build/vaga-q4_lite/vagastrata.exe`, CUDA 13.0,
  NVIDIA driver 616.56. RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.
  Qwen4-35B-A3B UD-IQ4_XS, shard 1 at revision `85a51187` (the draft layer of 2026-12-04).
- A: the 256K run config of docs/RUN.md before this experiment (int8 KV cache, the draft layer with `--spec 2`, `--resident-experts`,
  `--pool-affinity p-cores`, `--vram-reserve-mib 300`, `STRATA_MTP_KEEP=1`).
- B: the same, and `--kv-resident 20480`: 20,480 cells of each QSA layer stay in VRAM, and the whole KV cache is in
  page-locked RAM. 20,480 is the smallest value that the engine accepts.
- `vaga/bench_warm.py`: sessions in the order A, B, B, A, A, B; 2 warm-up and 6 measured requests in each session;
  4,139 prompt tokens and 128 written tokens. Free RAM at the start of each session: 23.9 to 24.0 GiB.
  Labels in [`data/bench_warm.jsonl`](data/bench_warm.jsonl): `exp19-*` (run 1), `exp19b-*` (run 2), `exp19c-*` (run 3),
  `exp19d-*` (run 4).

## Results [V]

**Memory after the start** (engine logs):

| | A: the KV cache in VRAM | B: `--kv-resident 20480` |
|---|---:|---:|
| KV cache in page-locked RAM | 0 | 2.58 GiB |
| Expert cache | 67 slots, 0.11 GiB | 1,608 to 1,614 slots, 2.55 GiB |
| RAM copy (limited by the shared GPU memory pool, EXP-0017) | 15.07 to 15.56 GiB | 12.69 to 12.70 GiB |
| Experts that only the model file holds | 0.5 to 1.0 GiB | 1.0 GiB |
| Draft layer in VRAM | 589 MiB | 324 MiB |
| VRAM free with everything loaded | 0 MiB | 359 to 433 MiB |
| Hit rate of the expert cache while the engine writes | 7.5 to 14.1% | 59.6 to 74.8% |

**Run 1: B stops.** In session 2, free RAM fell below the 1.5 GiB limit of the test tool in the first measured
request. Each prompt borrows about 1,325 cache slots (2.1 GiB) for its buffers. After the prompt, the engine fills
these slots again. Their experts are not in the RAM copy (the copy holds only the experts that the expert cache does
not hold), so the engine reads them from the model file through the file mapping. The mapped pages stay in the
working set of the engine, and Windows does not count them as available.

**Own prompt buffers** (`--no-prefill-borrow`, one one-shot start): 678 slots instead of 1,608, the 4,096-token prompt
in 2 chunks, read 801 tok/s. Rejected: the prompt path's own buffers take the VRAM of 930 slots.

**Run 2: B with `STRATA_FILE_RELEASE=1`.** This upstream switch (opt-in since v0.2.16) moves the mapped pages of the
borrowed slots to the standby list after the refill: they stay in the file cache and count as available. Upstream
measured it on a Windows laptop with 32 GB: available RAM 0.5 to 12.2 GiB (median), read speed −3.7 to −4.4% [C].

| Setup | Write (tok/s) | Read (tok/s) | Drafts accepted | Lowest free RAM |
|---|---:|---:|---:|---:|
| A: the KV cache in VRAM | 51.1 (sd 0.8) | 1,151 (sd 2) | 68% | 5.5 to 5.6 GiB |
| B: `--kv-resident 20480`, `STRATA_FILE_RELEASE=1` | 58.2 (sd 0.6) | 1,528 (sd 17) | 69% | 2.6 to 2.7 GiB |
| Change of B against A | +13.8% (95% range +10.4 to +17.1%) | +32.7% (+29.2 to +36.3%) | | −2.9 GiB |

- The write speed of B rises in each session (session 6: 53.6 to 64.0 tok/s), because the adaptive tier moves the
  often-used experts into the larger expert cache. A longer session can be faster [E].
- The mean GPU clock in B was 1,816 to 1,831 MHz, against 2,428 to 2,478 MHz in A: the GPU does more of the expert
  work. Peak GPU temperature: 68 to 69 °C in B, 71 °C in A.

**Run 3: 24,576-token prompts** (2 sessions of each setup, 1 warm-up and 4 measured requests; the prompt is
`vaga/bench/prompt.txt` twice, so the drafts accept much more than with normal text):

| Setup | Write (tok/s) | Read (tok/s) | Drafts accepted |
|---|---:|---:|---:|
| A: the KV cache in VRAM | 87.1 (sd 4.8) | 1,197 (sd 4) | 96% |
| B: `--kv-resident 20480`, `STRATA_FILE_RELEASE=1` | 112.5 (sd 0.5) | 2,011 (sd 4) | 86% |
| Change of B against A | +29.2% (95% range −19.0 to +77.4%) | +68.0% (+66.5 to +69.6%) | |

- At this length, 93.8 to 94.6% of the KV block reads of B hit VRAM. Each request read 180 to 185 MiB of the KV cache
  from RAM.

**Run 4: a larger RAM headroom** (`STRATA_RESIDENT_HEADROOM_GIB=7` instead of 4; labels `exp19d-*`; 3 + 3 sessions):

| Setup | RAM copy | Write (tok/s) | Read (tok/s) | Lowest free RAM |
|---|---:|---:|---:|---:|
| A: the KV cache in VRAM | 15.5 GiB | 51.0 (sd 0.9) | 1,156 (sd 6) | 5.0 to 5.5 GiB |
| B with a headroom of 7 GiB | 10.80 GiB | 49.9 (sd 0.7) | 1,585 (sd 5) | 2.3 to 2.6 GiB |
| Change of B against A | | −2.1% (95% range −5.9 to +1.6%) | +37.1% (+36.0 to +38.1%) | |

- The larger headroom does not keep more RAM free during a request. The RAM copy is 1.9 GiB smaller, but the experts
  that it no longer holds come from the model file through the mapping, and their pages stay in the working set.
  The write gain of B goes away, and only the read gain stays. Rejected.

**Output.** One-shot runs with a fixed setup (no drafts, `--adapt-swaps 0`, `--pcie-frac 0`, `--expert-cache 64`,
`STRATA_PREFILL_CPU_SHARE=0`; labels `exp19-exact-a` and `exp19-exact-b` in [`data/bench.jsonl`](data/bench.jsonl);
the prompt is `vaga/bench/prompt.txt` twice). The 128 greedy tokens after a 4,096-token prompt and after a
24,576-token prompt are the same with and without `--kv-resident 20480` (`output_sha1` `a59dd1d9a497` and
`5d5f479cd89a`). At 24,576 tokens, the engine reads the cells after the first 20,480 from RAM. Thus KV streaming does
not change the output. (A first try of these runs stopped at the start: a native pack needs `--spec`.)

**Quality.** B changes the output in one way: the adaptive tier puts more experts on the GPU, and the GPU computes an
expert differently from the CPU. The yardstick measured this path in [EXP-0010](EXP-0010-quality-gate.md) and
[EXP-0012](EXP-0012-precision-of-the-paths.md): with 1,500 expert slots, the perplexity was 2.5% lower than on the CPU
path (significant, t −3.3). The yardstick cannot measure KV streaming: it removes `--kv-resident` and reads texts of
1,000 tokens. The output check above covers KV streaming.

## Conclusion

- At 256K the VRAM of the int8 KV cache is worth more as expert slots: 94% of the KV reads still hit VRAM at 24K.
- `--kv-resident 20480` with `STRATA_FILE_RELEASE=1` is faster and gives the same output for the KV cache.
- With B, the lowest free RAM during a request is about 2.9 GiB lower (2.3 to 3.0 GiB in all runs, with 23.4 to 24.2 GiB
  free at the start). The engine's working set then holds mapped pages of the model file: the experts outside the RAM
  copy, and the borrowed experts before the refill releases them. These pages are not changed, so Windows can drop them
  without a write to the page file [E]. During one benchmark with B (EXP-0020), free RAM was so low that the run was
  stopped in session 3.
- A larger RAM headroom does not help (run 4): it only moves RAM from the copy to the mapped pages, and it costs the
  write gain. The way to more free RAM is in the engine: release the mapped pages of all file reads after use (Next
  steps).

## Next steps

- Release the mapped pages of all file reads after use (the CPU expert path too, not only the refill of the
  borrowed slots), and those of the borrowed experts during the prompt, to keep more RAM free (engine).
- Measure `--expert-cache-per-layer` on this setup (qwen4-35b-flash2 reports 46 to 87% hits with it [C]).
- The 128K run config can take the same change (not measured).

## Switches

No new switch. `STRATA_FILE_RELEASE` is an upstream switch.
