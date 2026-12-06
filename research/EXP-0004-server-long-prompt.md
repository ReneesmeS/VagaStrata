# EXP-0004: The API server with a 117K-token prompt

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Does the API server work at 256K context on the test laptop, and how fast does it read a long prompt?
- **Result:** Yes. It read 117,275 tokens at 931 tok/s, found the hidden fact, and answered the next turn from
  the prompt cache in 5.5 s.

## Setup

- Strata v0.2.25 with upstream PR #7790 and PR #7835, shape `q4_35b`.
- RTX 5060 Laptop GPU 8 GB, 32 GB RAM, Windows 11. Qwen4-35B-A3B UD-IQ4_XS.
- Run config: 256K context, int8 KV cache, draft layer on (`STRATA_MTP_KEEP=1`), `--resident-experts`,
  `--conversation-cache-mib 0`. Server: `python -m serve.server --engine strata --config <run config>`.

## Results [V]

| Check | Result |
|---|---|
| Server start | 25 s, engine loaded |
| Effort `off` | 79 tokens in 2.7 s, normal text |
| Effort `low`, a train timetable problem | Correct answer (13:37), 39.7 tok/s including the prompt |
| Effort `high` | 306 tokens, 44.2 tok/s |
| Effort `extreme` (not a valid word) | HTTP 400 |
| Hidden fact in 117,275 tokens | Read in 126 s (931 tok/s); correct answer |
| Next turn at that depth | 5.5 s for 207 tokens; 117,281 tokens came from the cache |

- Free RAM at the end: 3.1 GB. VRAM in use: 7,502 MiB.
- The first start failed: the default conversation cache took the RAM that the RAM copy needed
  (see [EXP-0002](EXP-0002-memory-modes.md)).

## Conclusion

- The server is usable at 256K context on this laptop with `--conversation-cache-mib 0`.

## Next step

- Repeat this test on each new build before the build becomes the daily build.
