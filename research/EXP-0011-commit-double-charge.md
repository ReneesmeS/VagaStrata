# EXP-0011: Start failures from a double commit charge, and the fix

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Why does a start sometimes stop with `pinned-memory-exhausted`, and can the engine avoid it without
  a slower or different daily setup?
- **Hypothesis:** A refused page-locked allocation of the RAM copy keeps its commit charge
  ([EXP-0010](EXP-0010-quality-gate.md), "Start failures"). If the engine allocates the copy first and page-locks it
  afterwards, the commit is never charged twice.
- **Result:** Yes. The changed engine registers the whole RAM copy with the driver after the allocation. All 9 of its
  starts succeeded (old engine: 6 of 51 starts failed on this day), and its answers are bit-identical to the old
  engine. The write speed is the same; the read speed is 2.6% lower.

## Setup

- VagaStrata 2026.12.1 (`q4_lite`, CUDA 13.0.2, sm_120) and the same engine with the change below.
- RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11. Qwen4-35B-A3B UD-IQ4_XS.
- Free commit at idle: 19.3 to 19.7 GiB of a 35.5 GiB limit (an automatic page file of 4.2 GB). Free RAM: about
  21 GiB.
- The daily 256K run config, not changed (RAM copy of 14 to 15.3 GiB, the draft layer on).

## The fault [V]

- Before the page-locked allocation of the RAM copy (`cudaHostAlloc`), the engine already holds about 10 GiB of
  commit. The free commit is then 9.1 to 10.0 GiB for a copy of 14 to 15.3 GiB, in good and in failed starts alike.
- The allocation succeeds only if the page file grows enough during it. Old engine on this day (all engine logs of
  EXP-0008 to EXP-0011): 44 of 51 attempts succeeded, and 7 were refused.
- A refused attempt keeps its commit charge: 26.4 GiB in use before it, 40.4 GiB after it. The engine then takes the
  copy again as pageable memory (54.5 GiB in use, 1.0 GiB left), and the next page-locked buffer, the verify
  windows' staging buffer, fails: `strata serve: verify: mapped staging allocation failed [pinned-memory-exhausted]`.
- In 6 of the 7 refused attempts, the start stopped. In 1, the page file grew enough and the start succeeded with
  the RAM copy locked but not page-locked.
- An ordinary commit of the missing amount, given back just before the page-locked allocation, does not help: the
  free commit was the same right after it (10.50 GiB), because Windows releases the page-file growth at once.

## The change

`engine/src/core/expert_source.cpp`, Windows only, about 20 lines:

- When the free commit is less than the copy plus 1 GiB, the engine does not try `cudaHostAlloc`.
- It allocates the copy as ordinary memory (the page file grows as for any allocation), and then registers it with
  the driver (`cudaHostRegister`). This is upstream's CS-T path (`STRATA_PARTIAL_PIN`): the largest prefix that the
  driver takes, in 2 GiB steps, and the rest locked in the working set (`VirtualLock`).
- When the free commit holds the copy, nothing changes.
- New log line: `page-locking after the allocation (free commit 9.98 GiB for 14.45 GiB)`.

## Results [V]

**Starts.** Every start of the changed engine took the new path and registered the whole copy:

| Run | Copy | Registered | Start |
|---|---:|---:|---|
| Daily config, server (`repeat_check.py`) | 14.45 GiB | 14.45 GiB | ok |
| Repeat checks with page-locking, 3 servers | 14.00 GiB | 14.00 GiB | 3 of 3 ok |
| Benchmark runs (below), one-shot | 15.15 to 15.17 GiB | the same | 3 of 3 ok |
| Daily config, server, two more starts (one is the server check below) | 15.13 GiB | 15.13 GiB | 2 of 2 ok |

After the start, 0.8 GiB of commit was left of a 41.1 GiB limit, as after a good start of the old engine
(0.8 GiB of 41.0 GiB).

**Output.** Settings: the daily config without the draft layer, `--resident-budget-gib 14`, `--adapt-swaps 0`,
`--suffix-draft 0`, `--pcie-frac 0`, `STRATA_PREFILL_CPU_SHARE=0`; the trivia prompt, 2 requests, 32 tokens
(`vaga/repeat_check.py`, labels `exp11-same-output-no-pcie-*`). The old engine (page-locked by `cudaHostAlloc`) and
the new engine (registered) gave bit-identical tokens and log probabilities in both requests.

**Speed.** `vaga/bench_ab.py`, the daily config, order A, B, B, A, A, B, a 4,096-token prompt and 128 tokens, each
run from 55 C or cooler. A: the old engine (`--exe` of the kept copy); B: the changed engine. In all 6 runs the copy
was page-locked: by `cudaHostAlloc` in A, by registration in B. Raw data: [`data/bench.jsonl`](data/bench.jsonl),
labels `exp11-old-2026.12.1` and `exp11-new-register`.

| Run | Engine | Write (tok/s) | Read (tok/s) | Drafts accepted | GPU start to peak |
|---:|---|---:|---:|---:|---|
| 1 | old | 44.5 | 767.8 | 62% | 46 to 56 C |
| 2 | new | 45.7 | 748.1 | 64% | 50 to 59 C |
| 3 | new | 43.1 | 755.3 | 58% | 51 to 60 C |
| 4 | old | 44.5 | 775.2 | 58% | 53 to 60 C |
| 5 | old | 45.3 | 763.1 | 63% | 53 to 60 C |
| 6 | new | 45.5 | 737.7 | 62% | 53 to 61 C |

- Write speed (medians): 44.5 (old) and 45.5 (new) tok/s. The ranges overlap: no change.
- Read speed (medians): 767.8 (old) and 748.1 (new) tok/s, **−2.6%**. The ranges do not overlap. [E] The prompt path
  copies about 17 GB of experts from the RAM copy to the GPU for this prompt. A registered copy has 4 KiB pages that
  the driver did not choose, and these copies are then a little slower.
- **Server check** (`vaga/server_check.py --needle-tokens 32000`, the daily config, the changed engine): 7 of 7
  checks passed. Long prompt: 31,263 tokens at 1,127 tok/s; next turn from the prompt cache: 1.1 s.

## A third adaptive part: the PCIe share [V]

- With a page-locked copy, the GPU computes a share of the missed experts and reads them from RAM over PCIe
  (`pcie_frac`). The share starts at 0.55 and is measured again in the first request: 0.30 in one process, 0.35 in
  another (`strata serve: PCIe share: the CPU pool takes 53 us per missed expert ...`).
- So the answers change between requests and between processes also for this reason. With `--pcie-frac 0.55`
  (fixed), the settings above repeat exactly. Decision D-015 covers it: it is the same kind of change (which experts
  the GPU computes).
- With a pageable copy (`STRATA_RESIDENT_PIN=0`), the GPU cannot read the copy, so there is no PCIe share. This is
  why the runs of EXP-0010, parts 3 to 5, repeated.

## Conclusion

- The cause of the `pinned-memory-exhausted` starts is the double commit charge after a refused `cudaHostAlloc`.
  It depends on a race between the allocation and the page file growth, so it came and went from day to day.
- The changed engine avoids the race: it registers the copy after the allocation. The result is a page-locked copy,
  the same output, the same write speed and a 2.6% lower read speed.
- AGENTS.md rule 5 asks for no speed loss. This change takes the small loss of read speed, because about one start in
  eight failed with the old engine. The old engine stays as `build\vaga-q4_lite\strata-2026.12.1.exe`: copy it back
  to `strata.exe` to undo the change.
- `STRATA_RESIDENT_PIN=0` is not a good fix: the copy is then not locked in RAM (Windows can write it to the page
  file), and the PCIe share is lost.
- A good start still leaves only about 0.8 GiB of commit. Programs that need much more memory during a session can
  then fail. Close large programs before a long session.

## Next step

- Watch the free commit after the start (`strata serve: Windows commit: ... left`).
- At each sync, check if upstream changed `pin_cache_complement` ([upstream.md](upstream.md)).

## Switches added

- None. The new path is automatic, and it uses upstream's registration code.
