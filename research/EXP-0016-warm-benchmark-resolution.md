# EXP-0016: The resolution of the warm-server benchmark

- **Date:** 2026-12-06
- **Status:** done
- **Question:** How small a change can `vaga/bench_warm.py` show, against the one-shot runs of `vaga/bench_ab.py`?
- **Hypothesis:** A warm server with several requests in each session gives a much smaller 95% range than cold
  one-shot runs, for the read speed and for the write speed.
- **Result:** For the read speed, yes: the 95% range of an A/A comparison was ±2.4% (3 + 3 sessions), against ranges
  5 to 22 points wide for `bench_ab.py`. For the write speed, no: −8.4 to +7.3%, as wide as the better one-shot
  comparisons. The write speed falls during a session and changes between sessions. A new finding: with much free
  RAM, the server does not start (the full RAM copy is larger than the GPU's shared WDDM segment).

## Setup

- VagaStrata `00f1578cb` (the engine of 2026.12.3). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB
  DDR5-5600, Windows 11. Qwen4-35B-A3B UD-IQ4_XS.
- The daily 256K run config: int8 KV cache, the draft layer (`STRATA_MTP_KEEP=1`), `--resident-experts`, the
  P-cores, `--vram-reserve-mib 300`, `--conversation-cache-mib 0`, and the three switches of
  [EXP-0013](EXP-0013-upstream-switches.md). A and B: the same config, with `--resident-budget-gib 14` (see "The
  start failure").
- `vaga/bench_warm.py` with its defaults: the order A, B, B, A, A, B; in each session 2 warm-up requests and 6
  measured requests; 4,139 prompt tokens (4,096 of the benchmark text, the chat template, the number of the request
  and the instruction); 128 written tokens; thinking off; temperature 0.
- Free RAM at the start of each session: 22.8 to 23.1 GiB (large programs closed). Lowest free RAM in a session:
  4.3 to 4.4 GiB. Raw data: [`data/bench_warm.jsonl`](data/bench_warm.jsonl), labels `exp16-a` and `exp16-b`.

## Results [V]

**The sessions** (the means of the 6 measured requests):

| Session | Setup | Write (tok/s) | Read (tok/s) | Drafts accepted | GPU start, peak (C) | SM clock (MHz) | Server start (s) |
|---:|---|---:|---:|---:|---|---:|---:|
| 1 | A | 39.5 | 1,053 | 67% | 44, 73 | 2,432 | 21.2 |
| 2 | B | 38.7 | 1,064 | 72% | 55, 71 | 2,408 | 21.2 |
| 3 | B | 37.1 | 1,064 | 67% | 55, 70 | 2,387 | 20.6 |
| 4 | A | 36.7 | 1,074 | 68% | 55, 71 | 2,414 | 21.6 |
| 5 | A | 38.6 | 1,073 | 71% | 55, 70 | 2,090 | 26.6 |
| 6 | B | 38.4 | 1,072 | 70% | 55, 69 | 2,422 | 20.6 |

**The A/A comparison:**

| | Write (tok/s) | Read (tok/s) |
|---|---:|---:|
| A, 3 sessions (sd of the session means) | 38.3 (1.5) | 1,067 (12) |
| B, 3 sessions | 38.0 (0.9) | 1,067 (5) |
| Change B against A | −0.6%, 95% range −8.4 to +7.3% | +0.0%, 95% range −2.4 to +2.4% |

**The one-shot comparisons** (`vaga/bench_compare.py` on the stored runs: 3 + 3 runs, 4,096-token prompts):

| Comparison | Write: 95% range (width) | Read: 95% range (width) |
|---|---|---|
| [EXP-0011](EXP-0011-commit-double-charge.md), old and new engine | −7.1 to +7.1% (14.2) | −5.2 to −0.5% (4.7) |
| [EXP-0013](EXP-0013-upstream-switches.md), daily and switches | −3.4 to +10.9% (14.3) | −2.2 to +11.9% (14.1) |
| EXP-0013, daily and overlap | −6.4 to +14.5% (20.9) | −10.9 to +10.6% (21.5) |
| [EXP-0015](EXP-0015-ports-0.2.28.md), 2026.12.2 and the ports | −13.6 to +31.4% (45.0) | −4.1 to +10.9% (15.0) |
| This experiment, warm A/A | −8.4 to +7.3% (15.7) | −2.4 to +2.4% (4.8) |

**In a session** (the mean of the 6 sessions, for each measured request):

| Request | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| Write (tok/s) | 38.7 | 39.5 | 39.0 | 37.9 | 37.8 | 36.1 |
| Read (tok/s) | 1,082 | 1,074 | 1,073 | 1,059 | 1,059 | 1,052 |

- From request 1 to request 6, the write speed falls by about 7% and the read speed by about 3%. The same happens in
  each session. [E] Heat is the likely cause: the CPU expert pool limits the write speed (EXP-0006), and the script
  waits only for the GPU to cool before a session.
- The draft acceptance of a request explains a small part of its write speed (correlation 0.37).
- The first warm-up request of a session read at 639 to 653 tok/s (250 in session 5, which also started slowly and
  had a lower SM clock); the second read at 1,043 to 1,079 tok/s. The two warm-up requests are necessary.
- Against the one-shot runs of 2026.12.3 (EXP-0015, setup B, 4,096 tokens): the warm server reads 44% faster
  (1,067 against 743 tok/s) and writes 16% slower (38 against 45 tok/s). [E] The write speed is lower because the
  RAM copy here is 14.0 GiB (the one-shot runs started with about 21.5 GiB of free RAM and could hold almost all
  16.1 GiB of experts), and because of the heat of the continuous load.

**The start failure.** The first try used the daily config without `--resident-budget-gib`, with 22.9 GiB of free
RAM. The server did not start:

- The engine made the full RAM copy (16.14 GiB, all experts) and registered it for the GPU. The next `cudaMalloc`
  (the token ID buffer of the prompt path, `engine/src/prefill/prefill.cpp`) failed with "out of memory", and the
  engine stopped with exit code 1.
- The cause is upstream issue #3725: Windows charges page-locked memory to the GPU's shared WDDM segment (about half
  of the RAM, which the commit check does not show). `engine/src/core/expert_source.cpp` cuts the RAM copy to fit
  this segment only with two or more CUDA devices. With one card, there is no cut.
- Today the RAM copies of 10.5, 12.8 and 14.0 GiB started, and 16.14 GiB did not. [E] The daily config makes the full
  copy when about 20.4 GiB of RAM is available when the copy is made (16.14 GiB plus 4 GiB of headroom and 0.25 GiB of
  margin), for example after a restart with no other programs.
- With 14 GiB, the Windows commit still had only 0.6 GiB free after the start, and the server worked. So the limit
  is the shared segment, not the commit.

## Conclusion

- Use `vaga/bench_warm.py` for read-speed changes of about 2.5% or more (3 + 3 sessions).
- For the write speed, 3 + 3 warm sessions are not more precise than the one-shot runs. A write-speed change of 2 to
  5% needs less heat drift (a rest for the CPU between sessions, fewer requests in a session) or more sessions.
- In a benchmark, set the RAM copy (`--set-arg=--resident-budget-gib=14`). Then the result does not depend on the free
  RAM, and the server starts.
- The daily setup can fail to start when much RAM is free. Two fixes are possible: `--resident-budget-gib` in the run
  config, or the cut of #3725 for one card in the engine.

## Next step

- Decide the fix of the start failure (docs/ROADMAP.md).
- Make the write-speed measurement of the warm benchmark more precise, then measure A/A again.

## Switches added

- None.
