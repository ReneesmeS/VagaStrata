# EXP-0007: The API server on the synced and trimmed build

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Does the API server work with the engine after the v0.2.27 sync and Phase A, as in
  [EXP-0004](EXP-0004-server-long-prompt.md)?
- **Result:** Yes. All 7 checks passed. The long prompt read 17% faster than on the old build, and the next turn
  took 1.3 s instead of 5.5 s.

## Setup

- **Build:** branch `phase-a` (upstream v0.2.27, our in-place GGUF reading, Phase A1 to A4), shape `q4_lite`,
  CUDA 13.0.2, sm_120. `strata.exe` 40.9 MB.
- **Hardware:** RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11.
- **Model:** Qwen4-35B-A3B UD-IQ4_XS, the same pack, draft layer and expert profile as before.
- **Run config:** 256K context, int8 KV cache, draft layer on (`STRATA_MTP_KEEP=1`), `--resident-experts
  --pool-affinity p-cores --vram-reserve-mib 300 --conversation-cache-mib 0`. Expert cache: 69 slots (0.11 GiB).
- **Load:** a Python test run used one CPU core at the same time. The speeds are therefore lower bounds.

## Method

`python vaga/server_check.py --url http://127.0.0.1:8090 --needle-tokens 117000` against
`python -m serve.server --engine strata --config <run config> --port 8090`.

## Results [V]

| Check | Result | EXP-0004 (old build) |
|---|---|---|
| Model list | `qwen4-35b-a3b-vaga` | |
| Effort `off` | 1.0 s, a normal short answer, no reasoning | 79 tokens in 2.7 s |
| Effort `low`, timetable question | Correct (13:37), 1.7 s | Correct (13:37) |
| Effort `high` | 300 tokens in 7.8 s (38.5 tok/s with the prompt) | 306 tokens, 44.2 tok/s |
| Effort `extreme` (not valid) | HTTP 400 | HTTP 400 |
| Hidden code in a long prompt | 113,039 tokens in 104 s (**1,092 tok/s**), correct | 117,275 tokens in 126 s (931 tok/s), correct |
| Next turn on the same prompt | **1.3 s**, correct | 5.5 s |

## Conclusion

- The synced and trimmed build serves correctly at 256K context. It can become the daily build.
- The long-prompt read speed is 17% higher than on the old build, also with a test run in parallel.
- The effort `high` write speed (38.5 tok/s) is a little lower than in EXP-0004 (44.2 tok/s). The questions
  are different and a test run was active, so this is not a fair comparison. Measure it again with
  `vaga/bench.py`.

## Switches added

- None.
