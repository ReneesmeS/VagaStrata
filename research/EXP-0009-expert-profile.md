# EXP-0009: An expert profile from real routing

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Does an expert profile from traced routing make VagaStrata faster than the uniform profile?
- **Hypothesis:** The RAM copy holds about 92% of the experts. With a real profile, the 8% on the SSD are the least
  used ones, and the GPU cache holds the most used ones.
- **Result:** No. Write speed +2% (within the noise), read speed -11%. The daily config keeps the uniform profile.

## Setup

- VagaStrata 2026.12.1, RTX 5060 Laptop GPU 8 GB, 32 GB DDR5-5600, Windows 11, Qwen4-35B-A3B UD-IQ4_XS.
- **Traces:** `terminal/tools/collect_profile_traces.py --mode routing --max-new 200` on 14 prompts of
  `tools/bench/profile_corpus.json` (code 4, maths 2, reasoning, chat 2, creative, science, tool use, summary,
  Chinese), 256K context without the draft layer. The traces hold the routing of the generated text only.
- **Profile:** `terminal/tools/make_profile.py --no-base --n-layer 40 --n-expert 256` (`expert-profile-traced.bin`).
- **Comparison:** `vaga/bench_ab.py`, the daily run config (256K, int8 KV cache, draft layer on), uniform (A)
  against traced (B), order A, B, B, A, A, B, 4,096-token prompt.

## Results [V]

How uneven the routing is (14 traces, 10,029 of the 10,240 experts used):

| The hottest ... experts | Share of the expert work | With a uniform profile |
|---:|---:|---:|
| 73 (the GPU cache with the draft layer) | 4.3% | 0.7% |
| 440 (the GPU cache without it) | 17.4% | 4.3% |
| 2,560 | 58.6% | 25.0% |
| 5,120 | 84.6% | 50.0% |

Speed:

| Profile | Write (tok/s) | Read (tok/s) | Drafts accepted |
|---|---|---|---|
| Uniform | 46.8, 45.7, 46.1 (median 46.1) | 782, 850, 842 (median 842) | 69%, 64%, 60% |
| Traced | 48.3, 45.9, failed (median 47.1) | 752, 750 (median 751) | 64%, 61% |

- The third traced run stopped with `pinned-memory-exhausted` at the allocation of the draft layer's staging
  buffer, with 20 GiB of the commit limit free at start. The cause is the limit on page-locked memory, not the
  commit limit (see [LIMITATIONS.md](../docs/LIMITATIONS.md)).

## Conclusion

- A profile from the routing of generated text does not help the write speed here, and it makes prompt reading
  11% slower. Prompt reading also uses the profile for its plan, and a ranking from generated text fits the prompt
  worse.
- Keep the uniform profile. The traced profile stays next to the pack for later tests.

## Next step

- A profile that also counts the prompt's routing, or one profile for prompt reading and one for writing.

## Switches added

- None.
