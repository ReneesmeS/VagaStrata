# EXP-0012: Where does the engine lose precision?

- **Date:** 2026-12-05
- **Status:** done
- **Question:** Do the speed defaults, the prompt path or the KV format lower the answer quality? Is a KL of about
  0.05 between the paths of the engine ([EXP-0010](EXP-0010-quality-gate.md)) normal for this model?
- **Result:** The 12 speed defaults for sm_120, two upstream switches and the 2026.12.2 build are bit-exact. Our model
  does not use the 4-bit prompt path. llama.cpp shows the same sensitivity on plain text. The int8 KV cache does not
  change the perplexity significantly. Experts on the GPU give a significantly lower perplexity than experts on the
  CPU (−2.5%), mostly on the agent text with its chat markup.

## Setup

- VagaStrata 2026.12.2 (`q4_lite`). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600,
  Windows 11. Qwen4-35B-A3B UD-IQ4_XS. llama.cpp b12974 for the anchor.
- The yardstick (`vaga/yardstick.py`): 5 texts of 1,000 tokens, read through the verify windows; experts on the
  CPU, no adaptive tier, no prompt lookup, no prompt cache, an fp16 KV cache unless noted;
  `--drop-arg=--mtp --set-arg=--resident-budget-gib=14 --env STRATA_RESIDENT_PIN=0`. The reference is the run of
  EXP-0010 (`yardstick-ref-fp16-cpu`). Raw data: [`data/yardstick.jsonl`](data/yardstick.jsonl).
- Significance: the paired change of the log loss per token, run minus reference, with its standard error
  (t = mean / standard error; |t| above 2 is significant).

## Results [V]

**Bit-exact changes.** These runs gave a result file that is byte-identical to the reference (KL 0, top-1 100%):

| Run | Change |
|---|---|
| The 2026.12.2 build | the engine change of [EXP-0011](EXP-0011-commit-double-charge.md) |
| All 12 speed defaults for sm_120 off | `STRATA_SM120_PERF=0` |
| Upstream #8017 and #7916 switches on | `STRATA_DF_PLE=1`, `STRATA_GRAPH_PRIO=1`, `STRATA_LFUSE_PAIR=0` |

**The prompt path.** The default `STRATA_PREFILL_NVFP4=w4a4` falls back to W4A8 for a model without calibrated
`input_scale` tensors (`nvfp4_prefill_mode.hpp`). Our model has none. With `STRATA_PREFILL_NVFP4=fp16`, the 20
prompt-path results (yardstick `prompt` mode) were byte-identical to the default: the switch has no effect on this
model. Against the decode path at the same 15 positions, the prompt path gave a mean KL of 0.034 (maximum 0.169), the
same top token at 14 positions, and a better log probability of the next token at 6 positions and a worse one at 4.

**The anchor: llama.cpp b12974,** `llama-perplexity -c 512 --chunks 2`, q8_0 against f16 KV cache, the same texts:

| Text | llama.cpp KL | llama.cpp same top | Ours: int8 against fp16 KL |
|---|---:|---:|---:|
| code | 0.004 | 98.6% | 0.007 |
| docs | 0.023 | 91.8% | 0.018 |
| English | 0.028 | 91.6% | 0.030 |
| other languages | 0.011 | 94.7% | 0.018 |
| agent transcript | 0.006 | 99.0% | 0.164 |

- `llama-perplexity` reads the chat markup of the agent text (15 `<|im_start|>`, 15 `<|im_end|>`, tool-call and think
  tags) as plain text. The yardstick reads it as special tokens. So the agent row compares different token sequences.
- With the agent text as plain text (the sequence of llama.cpp), our int8 against fp16 KL was 0.010 (positions 256 to
  510) and 0.007 (positions 768 to 998), and our fp16 perplexity on positions 256 to 510 was 1.43 (llama.cpp: 1.47).
- So on plain text the model is about as sensitive in llama.cpp as in our engine. The large differences come with
  the special tokens of a chat.

**KV formats and expert placement** (yardstick, against the fp16 reference):

| Run | Mean KL | Top-1 | Perplexity change, all texts (95% range) | t | Agent text |
|---|---:|---:|---|---:|---:|
| int8 KV cache (the setting of the run config) | 0.048 | 93.4% | +0.90% (−0.52% to +2.35%) | +1.3 | +4.0% (t +1.2) |
| fp8 KV cache (`--kv fp8`, same size) | 0.055 | 93.1% | −0.18% (−1.72% to +1.39%) | −0.2 | −1.0% (t −0.3) |
| 1,500 expert-cache slots (11 to 16% of the expert work on the GPU) | 0.055 | 93.5% | −2.53% (−4.03% to −1.02%) | −3.3 | −11.0% (t −3.4) |

- The KV formats do not change the perplexity significantly. The +0.9% of the int8 KV cache in EXP-0010 is within
  the noise of 5,000 tokens.
- The experts on the GPU give a significantly lower perplexity. The CPU expert kernels quantize the activations as
  Q8_K, 8 bits with one scale for each 256 values (`iq_avx2.cpp`, the same rule as ggml-cpu).

## Conclusion

- No speed default of upstream costs quality on this model. Keep them.
- KL is not a quality measure by itself here: this model reacts to small changes (llama.cpp too). Use the paired
  perplexity test (decision D-014).
- [E] Large values at the positions of special tokens can explain the agent results: a format with one scale for many
  values (the int8 KV cache, Q8_K activations) loses precision there. The GPU path, which does better, was measured;
  the cause is not proven.
- The best lead for quality is the CPU expert path: finer activation scales (for example one scale for each 32
  values) on the CPU. This is kernel work. The yardstick can measure it.

## Next step

- A roadmap item: the precision of the CPU expert path (activation scales), measured with the paired yardstick test.
- More text for the yardstick when a result is close to the noise (5,000 tokens give a 95% range of about ±1.5%).

## Switches added

- None.
