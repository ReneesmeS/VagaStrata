# EXP-0020: Qwen's draft layer of 2026-12-07

- **Date:** 2026-12-08
- **Status:** done. The new draft layer is in shard 1 and in `<pack>/mtp-rt-1207`.
- **Result:** With `--spec 3`, the new draft layer writes 8.2% faster than the old one with `--spec 2` (95% range −2.2
  to +18.7%: probable, not proved). A verify window then gives about 2.1 written tokens instead of about 1.7. The read
  speed does not change.
- **Question:** Does the draft layer of 2026-12-07 make the server write faster on this laptop? The output stays that
  of the main model: the main model checks each draft token.
- **Hypothesis:** Qwen's new weights raise the acceptance of draft tokens 2 and 3 (0.87 / 0.49 / 0.16 to
  0.85 / 0.68 / 0.54 on a B200, Unsloth [C]; +29% write speed on an RTX 4070 Laptop 8 GB, Strata8GB [C]). The
  acceptance of draft token 1 does not rise. Thus the gain needs windows with 2 or more draft tokens (`--spec 3` or
  more).

## Setup

- Qwen replaced the draft layer of Qwen4-35B-A3B on 2026-12-07 (Hugging Face `Qwen/Qwen4-35B-A3B`, revision
  `e45bb952`). Unsloth updated its GGUF files the same day: only `blk.40` of shard 1 changed (revision `9bf175881f72`).
- Unsloth's `MTP/graft_mtp.py` (read before use) brought our shard 1 to that revision in place. It read the draft
  layer's range (0.59 GB) from Hugging Face, checked the SHA-256 of the old and of the new file, wrote only the range
  and read it back. Time: 1 min 42 s. SHA-256 of the new shard 1:
  `9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832` ([models.md](models.md)).
- `terminal/tools/mtp_rt_q4.py` made the draft layer runtime `<pack>/mtp-rt-1207` from the new shard 1 (Q2_0 experts,
  as before; 3 min 50 s). Its `dense.bin` and `experts.bin` differ from those of `<pack>/mtp-rt`; `dense.txt` (the
  layout) is the same.
- The engine reads the draft layer only from `--mtp <runtime>`. The trunk does not read `blk.40`, so the patch does
  not change the main model.

## Results [V]

`vaga/bench_warm.py` on the setup of [EXP-0019](EXP-0019-kv-in-ram.md) (`--kv-resident 20480`,
`STRATA_FILE_RELEASE=1`), `--spec 2` for both, labels `exp20-old1204` and `exp20-new1207` in
[`data/bench_warm.jsonl`](data/bench_warm.jsonl):

| Session | Draft layer | Write (tok/s), mean of 6 | Read (tok/s), mean of 6 | Drafts accepted |
|---|---|---:|---:|---:|
| 1 | 2026-12-04 | 60.8 | 1,544 | 72% |
| 2 | 2026-12-07 | 56.4 | 1,545 | 65% |

- The run was stopped in session 3 of 6, at very low free RAM (see EXP-0019: the server keeps 2.9 GiB less RAM free
  during a request with the KV cache in RAM).
- One session for each setup gives no comparison. With `--spec 2`, each verify window has one draft token (75 drafts
  for 128 written tokens), and the new weights do not raise the acceptance of draft token 1. A result without a
  gain at `--spec 2` agrees with the hypothesis.

**The new draft layer with `--spec 3`** (two draft tokens in each window). The same setup; three runs of
`vaga/bench_warm.py --sessions 1` in the orders old/new, new/old, old/new, so the sessions are in the order A, B, B, A,
A, B. Labels `exp20b-old-s2` and `exp20b-new-s3`; free RAM 24.1 to 24.2 GiB at the start, 2.7 to 3.0 GiB at the lowest.

| Setup | Write (tok/s) | Read (tok/s) | Drafts accepted | Written tokens for each verify window |
|---|---:|---:|---:|---:|
| A: the draft layer of 2026-12-04, `--spec 2` | 57.0 (sd 1.4) | 1,540 (sd 27) | 67% (941 of 1,406) | about 1.7 |
| B: the draft layer of 2026-12-07, `--spec 3` | 61.7 (sd 2.8) | 1,545 (sd 34) | 54% (1,193 of 2,212) | about 2.1 |
| Change of B against A | +8.2% (95% range −2.2 to +18.7%) | +0.3% (−4.4 to +5.0%) | | |

- B needs about 19% fewer verify windows for the same text (a window writes its accepted drafts and one token
  more), but each window reads one token more.
- The write speed resolution of the warm benchmark is about ±8% (EXP-0016), so the gain is probable, not proved. It
  agrees with the claims of others (above).
- The output: the main model checks each draft token, so a draft layer changes the text only at near-ties
  ([LIMITATIONS.md](../docs/LIMITATIONS.md), "MTP changes the text a little"). The yardstick does not use drafts.

## Conclusion

- Use the draft layer of 2026-12-07 with `--spec 3`.

## Next steps

- `--spec 4` with `--spec-min-p 0.5`, and a draft layer with IQ4_NL experts (`terminal/tools/qwen4_mtp_rt.py`,
  upstream #7786) instead of Q2_0: the Q2_0 experts can lower the acceptance.

## Switches

None.
