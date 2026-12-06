# EXP-0005: Is the sync to upstream v0.2.27 slower or less correct?

- **Date:** 2026-12-04
- **Status:** done
- **Question:** After the merge of upstream v0.2.27, is the engine slower, or is its output worse?
- **Hypothesis:** Upstream added Qwen4 speed changes (`STRATA_Q4_OPT`) that only the `q4_lite` shape name
  compiles. The new build should not be slower.
- **Result:** The new build is not slower. Without the draft layer, it writes 26 to 40% faster (medians).
  Where the outputs of the two builds differ, the new build takes the top token of the reference (llama.cpp).

## Setup

- **Old build:** `base-0.2.25`, commit 27a0eea04 (upstream v0.2.25, PR #7790, PR #7835), shape `q4_35b`.
- **New build:** `sync-0.2.27`, commit d7f8ddda2 (upstream v0.2.27 and our in-place GGUF reading), shape `q4_lite`.
- Both: CUDA 13.0.2, sm_120, Visual Studio 2022, the same pack, draft layer and expert profile.
- **Hardware:** RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.
- **Model:** Qwen4-35B-A3B UD-IQ4_XS.
- **Settings:** 256K context, int8 KV cache, `--resident-experts --pool-affinity p-cores --vram-reserve-mib 300
  --spec 2 --conversation-cache-mib 0`, `STRATA_MTP_KEEP=1`. "Draft layer off" removes `--mtp`.
- **Free RAM at start:** 19.3 to 21.9 GiB.

## Method

- [`vaga/bench.py`](../vaga/bench.py): one-shot runs, prompts of 512 and 4,096 tokens from
  `vaga/bench/prompt.txt`, 128 greedy tokens. The old build ran first in each pair.
- Raw data: [`data/bench.jsonl`](data/bench.jsonl), labels `base-0.2.25` and `sync-0.2.27`.
- Output check: where the outputs differ first, llama.cpp b12974 (same model, `q8_0` KV) gave its top-5 next
  tokens for the same token prefix.

## Results

Write speed (tok/s), each run [V]:

| Draft layer | Prompt | Old build | New build | Change of the medians |
|---|---:|---|---|---:|
| off | 512 | 25.4, 30.5 | 35.2, failed (see below) | +26% |
| off | 4,096 | 25.7, 26.8 | 32.1, 41.2 | +40% |
| on | 512 | 42.2, 34.5 | 38.8, 39.2 | +2% |
| on | 4,096 | 32.9, 38.1 | 38.6, 34.1 | +3% |

Read speed (tok/s), each run [V]:

| Draft layer | Prompt | Old build | New build | Change of the medians |
|---|---:|---|---|---:|
| off | 512 | 138, 148 | 147 | +3% |
| off | 4,096 | 354, 424 | 434, 581 | +30% |
| on | 512 | 170, 170 | 182, 179 | +6% |
| on | 4,096 | 636, 614 | 675, 707 | +11% |

- Draft acceptance (second runs): old 72% and 66%, new 66% and 55%.
- Peak VRAM: 6.9 GB without the draft layer, 7.3 to 7.5 GB with it. Peak engine RAM: 16.3 to 17.1 GiB.

Output check at the first different token [V]:

| Case | Old build took | New build took | llama.cpp top 3 |
|---|---|---|---|
| 512 prompt, token 27 | ` your` | `\n` | `\n` 27.4%, ` the` 27.4%, ` your` 24.3% |
| 4,096 prompt, token 33 | ` when` | `.` | `.` 15.6%, `;` 14.3%, ` when` 12.4% |

- Before these tokens, the two builds gave the same 27 and 33 tokens.
- Both positions are near-ties. At both, the new build took the top token of llama.cpp; the old build took the third.

Other observations [V]:

- **The output changes from run to run.** The old build gave different text in two runs with the same settings,
  with and without the draft layer. So the same tokens are not a usable check between builds on this machine.
- **One run failed.** The new build stopped once with `pinned-memory-exhausted`: only 0.8 GiB of the Windows
  commit limit was left. This failure also occurred with the old build on an earlier day
  (see [EXP-0002](EXP-0002-memory-modes.md)).
- **The draft layer helps less on the new build.** At 256K with a 4,096-token prompt (medians), it adds +35% on
  the old build (26.3 to 35.5 tok/s). On the new build it adds -1% (36.7 to 36.4 tok/s), or +13% without the run
  that had the most free RAM (32.1 to 36.4 tok/s). The speed without the draft layer went up.

## Conclusion

- The sync passes: the new build is not slower, and its output agrees with the reference at the near-ties.
- Single runs are noisy on this machine: speed depends on free RAM and on the draft acceptance of the text.
- The new build can become the daily build after a server test (see [EXP-0004](EXP-0004-server-long-prompt.md)).

## Next step

- Use the protocol of [BENCHMARK.md](../docs/BENCHMARK.md): alternate the order of the builds and run each case
  three times.
- Find out if the draft layer is still worth its VRAM at 256K on the new build ([EXP-0006](EXP-0006-where-the-time-goes.md)).

## Switches added

- None.
