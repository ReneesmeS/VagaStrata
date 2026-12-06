# EXP-0010: Answer quality and repeatability (the gate and the yardstick)

- **Date:** 2026-12-04
- **Status:** the causes of the changing answers are found (parts 3 and 4); the quality question is open (part 5)
- **Question:** Does VagaStrata give the same answers as llama.cpp on the same model, apart from near-ties?
- **Result:** Not always. The prompts are identical (same prompt token counts), and where the answers share tokens
  the log probabilities agree closely. But VagaStrata's first-token probabilities change between runs of the same
  prompt (a gap of 0.29 in one run, 0.76 in the next), and llama.cpp's do not. This is more than rounding noise.
- **Result, parts 3 to 5:** Two adaptive parts of the engine change the answers between requests: the adaptive
  tier (the main cause) and the draft policy. Prompt reuse does not. With `--adapt-swaps 0` and no drafts, the
  answers are bit-identical. Paths that should give the same numbers differ by a mean KL of about 0.05: the int8 KV
  cache against fp16, and a share of the experts on the GPU against the CPU. (EXP-0012: the +0.9% perplexity of the
  int8 KV cache is not significant.)

## Setup

- A: VagaStrata 2026.12.1, the daily server config (256K, int8 KV cache, draft layer on).
- B: llama.cpp b12974 `llama-server --jinja`, 256K, `q8_0` KV cache (the reference).
- Hardware: RTX 5060 Laptop GPU 8 GB, 32 GB DDR5-5600, Windows 11. Model: Qwen4-35B-A3B UD-IQ4_XS.
- Tool: `vaga/quality_check.py`: 8 English prompts of `tools/bench/profile_corpus.json`, chat API, thinking off,
  temperature 0, 64 tokens, top-5 log probabilities. A near-tie is a gap below 0.2 in both engines.
- Raw data: [`data/quality.jsonl`](data/quality.jsonl).

## Results [V]

Run 2 (with prompt token counts):

| Prompt | Prompt tokens A / B | Same tokens | Mean abs dlogp | First difference (A / B) | Gap A | Gap B |
|---|---|---:|---:|---|---:|---:|
| chat | 47 / 47 | 38 of 64 | 0.038 | ` at` / ` up` | 0.35 | 0.11 |
| code | 49 / 49 | 64 of 64 | 0.007 | none | | |
| maths | 83 / 83 | 64 of 64 | 0.035 | none | | |
| reasoning | 72 / 72 | 64 of 64 | 0.022 | none | | |
| creative | 51 / 51 | 8 of 64 | 0.093 | ` noticed` / ` had` | 0.59 | 0.41 |
| science | 53 / 53 | 8 of 64 | 0.014 | `Think` / `##` | 0.11 | 0.14 |
| business | 51 / 51 | 23 of 64 | 0.063 | `I` / `Thank` | 0.26 | 0.15 |
| trivia | 45 / 45 | 0 of 64 | - | `##` / `'T` | 0.76 | 0.06 |

- In run 1, code, maths and reasoning differed at tokens 7, 11 and 28; in run 2 they matched for all 64 tokens.
- In run 1, the trivia gap of A was 0.29; in run 2 it was 0.76. llama.cpp gave the same answers and gaps in both runs.

## Results, part 2: the same server, the same prompt [V]

Draft layer off, `STRATA_PREFILL_CPU_SHARE=0`, `--resident-budget-gib 14`. One server process, the trivia prompt
three times (first token, top 3):

| Request | GPU expert cache on | GPU expert cache off (`--expert-cache 0`) |
|---:|---|---|
| 1 | `##` 0.581, `'T` 0.176, `"The` 0.105 | `##` 0.581, `'T` 0.176, `"The` 0.105 |
| 2 | `##` 0.731, `'T` 0.148, `**` 0.050 | `##` 0.731, `'T` 0.148, `**` 0.050 |
| 3 | `##` 0.530, `'T` 0.346, `**` 0.048 | `##` 0.530, `'T` 0.346, `**` 0.048 |

- The change is not random: each request number gives the same numbers in two server processes.
- The GPU expert cache is not the cause. **Correction (part 3):** with an expert profile in the run config, the
  engine reads `--expert-cache 0` as `auto` (`engine/src/program/generate.cpp`: "so it means auto"). The right
  column therefore also had the expert cache on, and this test did not rule the expert cache out.
- The creative prompt also wrote different text in different requests (`Marguer` and `Maren`).
- Two runs of the gate with the same settings on both sides (A against A) differed on all 8 prompts.

## Conclusion of parts 1 and 2

Part 3 tests these points. Prefix reuse is not a cause, and the expert cache was not ruled out (see the correction
above).

- The gate works and is cheap (about 5 minutes, two engine starts, no download).
- Two sources of change, from the data and the source code:
  1. **Prefix reuse (hypothesis).** From the second request on, the server reuses the cached prompt. The logits of
     the prompt's last position then come from another code path (the token path, not the prompt path), and the
     two paths give probabilities that differ by up to about 0.2.
  2. **A measured CPU share (from the source).** By default, the CPU share of prompt reading comes from measured
     timings (`prefill.cpp`, `cpu_share_env`), so one-shot runs take different paths. `STRATA_PREFILL_CPU_SHARE=0`
     fixes the share.
- This is a quality question, not only a repeatability question: on the trivia prompt, VagaStrata prefers `##`
  by 0.18 to 0.58, and llama.cpp prefers `'T`. Which path is closer to the true model is open. A BF16 reference
  needs about 70 GB, which we do not download (decision D-012).
- VagaStrata does not pass the gate with the strict rule. Ruled out: the chat template (same prompt token
  counts), the GPU expert cache (same numbers without it) and the draft layer (the change stays without it).

## Results, part 3: the causes of the changing answers [V]

- **Setup:** the daily 256K run config without the draft layer (`--drop-arg=--mtp`), `--resident-budget-gib=14`,
  `STRATA_PREFILL_CPU_SHARE=0` and `STRATA_RESIDENT_PIN=0` (see "Start failures" below). Same build and hardware as
  above. The trivia prompt (index 43), 32 tokens, 6 requests to one server for each setup.
- **Tool:** `vaga/repeat_check.py --times 6 --max-new 32` with `--set-arg` for each change.
  Raw data: [`data/repeat.jsonl`](data/repeat.jsonl), labels `exp10-*`.

| Setup | Change | Probability of the first token's top choice, requests 1 to 6 | Repeatable |
|---|---|---|---|
| A | none | `##` 0.484, `**` 0.338, `##` 0.770, 0.486, 0.571, 0.553 | no |
| B | `--prompt-cache=0` (no prompt reuse) | `##` 0.484, 0.482, 0.373, `'T` 0.326, `##` 0.444, 0.436 | no |
| C | `--adapt-swaps=0` (no adaptive tier) | `##` 0.484 in all 6 | first token yes; later tokens no |
| D | as C, and `--suffix-draft=0` (no prompt lookup) | `'T` 0.517 in all 6 | yes, bit-identical |
| E | as D, and `--short-read=0` (the batched prompt path) | `##` 0.459 in all 3 | yes, bit-identical |

1. **Prompt reuse is not a cause.** With the reuse off (B), the answers still change. In C, requests 2 to 6 reuse
   40 of the 45 prompt tokens, and their first token is bit-identical to request 1, which reads all 45.
2. **The adaptive tier is the main cause.** It moves the experts that a request uses into the expert cache. The GPU
   computes the experts in the expert cache, and the CPU computes the others. The two give different results.
   In B, the hit rate of the expert cache was 24% in request 1 and 44 to 46% in requests 2 to 6. With
   `--adapt-swaps=0` (C), the first token repeats.
3. **The draft policy is the second cause.** It chooses the size of the verify windows from measured times, and the
   times change after each request. In C, request 1 drafted 4 tokens and requests 2 to 6 drafted 3. From token 5 on,
   the log probabilities of requests 2 to 6 differ from request 1 by up to 0.13 (the tokens stay the same). Without
   drafts (D), all requests are bit-identical. Upstream has a fix: a table of window costs that the engine learns one
   time (`"draft_costs": true` in the run config). On CUDA, upstream keeps it off because it measured 1.5% less speed
   on an RTX PRO 5000 [C] (`terminal/serve/server_parts/engines.py`, `draft_costs_default`).
4. The first request is bit-identical in three server processes (A, B, C: `##` 0.484, `'T` 0.149, `"The` 0.143).
5. Ruled out by the source code: the n-gram table's row cache. It copies the raw bytes of a row, so a hit gives the
   same values as a read (`engine/src/ngram/ple_reader.cpp`). The prompt-lookup drafter starts empty for each
   request (`generate.cpp`, `sfx.reset()`).
6. In these short runs, the write speed was 33 to 36 tok/s without the adaptive tier, and 36 to 41 tok/s with it
   (from request 2 on). This is not a benchmark.

## Results, part 4: the KV format and the read path of the prompt [V]

A prompt of up to 64 new tokens goes through the verify windows (`--short-read`, default 64), not the batched prompt
path. Without prompt lookup, the windows are 1 or 2 tokens wide. With it, they are up to 12 tokens wide.
Settings as in part 3, with `--adapt-swaps=0` and 440 expert-cache slots in all rows.

| Setup | The prompt goes through | KV cache | Context | P(`##`) | P(`'T`) |
|---|---|---|---|---:|---:|
| D | verify windows of 1 or 2 tokens | int8 | 256K | 0.158 | 0.517 |
| F2 | verify windows of 1 or 2 tokens | int8 | 8K | 0.158 | 0.517 |
| F | verify windows of 1 or 2 tokens | fp16 | 8K | 0.813 | 0.087 |
| E | the batched prompt path | int8 | 256K | 0.459 | 0.181 |
| C | verify windows of up to 12 tokens | int8 | 256K | 0.484 | 0.149 |
| llama.cpp b12974 | its prompt path | f16 | 8K | `##` 0.31 ahead of `'T` | |
| llama.cpp b12974 (part 1) | its prompt path | q8_0 | 256K | `'T` 0.06 ahead of `##` | |

- The KV format alone changes the first token of this prompt: int8 gives `'T`, fp16 gives `##`. The context size
  has no effect (D and F2 are bit-identical).
- llama.cpp moves in the same direction when its KV cache changes from f16 to q8_0.
- [E] The batched path and the wide windows give results near the fp16 result, because they do the attention between
  the tokens of one window without the int8 step.

## Results, part 5: the gate and the yardstick [V]

**The gate** (`vaga/quality_check.py`) against llama.cpp b12974 with an f16 KV cache at 8K
(`--b-set-arg=--cache-type-k=f16 --b-set-arg=--cache-type-v=f16 --b-set-arg=--ctx-size=8192`). Raw data:
[`data/quality.jsonl`](data/quality.jsonl), labels `exp10-g1-*` and `exp10-g2-*`.

| VagaStrata path (settings of D and E) | Not a near-tie | All 64 tokens the same |
|---|---|---|
| D: verify windows of 1 or 2 tokens | 3 of 8 prompts (code, reasoning, trivia) | 1 prompt (chat) |
| E: the batched prompt path | 4 of 8 prompts (chat, creative, science, trivia) | 2 prompts (maths, reasoning) |

Both paths fail the gate. The gate cannot show which path is closer to the model: after the first different token,
the rest of the two answers cannot be compared.

**The yardstick** (`vaga/yardstick.py`, a wrapper of upstream's `terminal/tools/quant_quality.py`) reads 5 texts of
1,000 tokens (code, docs, English, other languages, an agent transcript) through the verify windows of 1 or 2 tokens.
At each position it records the log probability of the next token of the text and the 64 most likely tokens. Fixed:
the experts on the CPU, no adaptive tier, no prompt lookup, no prompt cache. Reference: this setup with an fp16 KV
cache. Raw data: [`data/yardstick.jsonl`](data/yardstick.jsonl). Each run takes about 5 minutes.

| Run | Top-1 agreement | Mean KL | KL p99 | Perplexity (reference 6.417) | Agent text (reference 37.01) |
|---|---:|---:|---:|---:|---:|
| int8 KV cache | 93.4% | 0.048 | 0.66 | 6.475 (+0.9%) | 38.50 (+4.0%) |
| fp16 KV cache, 1,500 expert-cache slots | 93.5% | 0.055 | 0.86 | 6.254 (−2.5%) | 32.93 (−11%) |

- With the int8 KV cache, about one token in 15 gets another top choice. The agent text changes most (KL 0.16).
- In the second run, only 11 to 16% of the expert work ran on the GPU. This small share changes the output as much
  as the KV format does. On the other 4 texts, the perplexity changes are small and go both ways (−1.6% to +1.1%).
  Most of the total change comes from the agent text. So this run does not show that one path is more accurate.
- In this engine, paths that should give the same numbers differ by a mean KL of about 0.05. It is not known if the
  model is this sensitive, or if one of the paths loses precision. The same measurement in llama.cpp will tell.

## Start failures [V]

- With the settings of part 3 and the default page-locked RAM copy, 2 of 2 starts stopped with
  `pinned-memory-exhausted`. The draft layer was off, so the draft layer is not the cause.
- The engine log shows the cause. The page-locked allocation of the RAM copy (14 GiB) fails, but its commit charge
  stays: 26.4 GiB in use before the attempt, 40.4 GiB after it. The engine then allocates the RAM copy again as
  pageable memory: 54.5 GiB in use, 1.0 GiB left. Then the small staging buffer of the verify windows fails
  (`strata serve: verify: mapped staging allocation failed`).
- With `STRATA_RESIDENT_PIN=0`, the RAM copy is pageable from the start. All 12 starts of this file with it
  succeeded (repeat checks, gates and yardstick runs, all without the draft layer). Its effect on the speed is not
  measured yet.
- Free commit at idle: 19.3 GiB of a 35.5 GiB limit. Free RAM: 21.3 GiB.
- [EXP-0011](EXP-0011-commit-double-charge.md) fixes the cause in the engine. The daily config does not use
  `STRATA_RESIDENT_PIN=0`: the copy is then not locked in RAM, and the GPU loses its PCIe share of the experts.

## Conclusion

- The answers change between requests because of two adaptive parts of the engine, not because of prompt reuse:
  1. the adaptive tier: it changes which experts the GPU computes;
  2. the draft policy: it changes the verify windows with the measured times.
- With `--adapt-swaps 0` and without drafts, the engine is bit-repeatable. The daily config needs a repeatable setup
  that keeps the draft layer: `--adapt-swaps 0` with `"draft_costs": true` is the candidate.
- The quality question is larger than the gate. Paths that should agree differ by a mean KL of about 0.05. The int8
  KV cache gave 0.9% more perplexity (4.0% on the agent text) against fp16; [EXP-0012](EXP-0012-precision-of-the-paths.md)
  shows with a paired test that this is within the noise.
- The yardstick (5,000 positions, teacher-forced) is a better instrument than the gate (8 greedy answers). Use the
  yardstick for each change that can alter the output (decision D-013).

## Next step

1. Measure llama.cpp's own differences on the yardstick texts: f16 against q8_0 KV cache (`llama-perplexity
   --kl-divergence-base` and `--kl-divergence`). If its KL is much smaller than 0.05, look for a loss of precision in
   our int8 KV cache and in the CPU and GPU expert paths.
2. Test the candidate repeatable daily setup with the draft layer on: `--adapt-swaps 0`, `"draft_costs": true` and
   `STRATA_RESIDENT_PIN=0`. Measure the repeatability (`repeat_check.py`) and the speed against the current config
   (A, B, B, A, three runs each).
3. Choose the KV format with the yardstick: int8 at 256K, or fp16 at 128K (about the same VRAM).
4. Report the commit charge of the failed page-locked attempt to upstream, if no issue exists.

## Switches added

- None. This file uses switches that upstream has: `--adapt-swaps`, `--suffix-draft`, `--short-read`,
  `--prompt-cache`, `STRATA_RESIDENT_PIN`.
