# EXP-0028: The RAM copy follows the use

- **Date:** 2026-12-21 and 2026-12-22
- **Status:** done
- **Result:** Yes. With 20.5 GiB of free RAM at the start, a verify window of the warm server reads about 16 instead of
  68 experts from the file, and the first token after a 4,096-token prompt comes after 2.3 to 2.5 s instead of 4.2 to
  5.2 s. One-shot runs read 47% faster. The write speed of this change alone is within the noise; together with
  [EXP-0029](EXP-0029-dense-blocks.md) it is 16% higher ([EXP-0030](EXP-0030-dflash2.md)).
- **Question:** With `--resident-experts`, the experts that fit neither in the VRAM nor in the RAM copy are read from
  the model file. Can the engine choose the experts of the RAM copy while it runs, so that few windows need the file?
- **Hypothesis:** The start fills the RAM copy by the rank of the expert profile, before it is known which experts the
  text needs. Only an exchange with the VRAM changed it after that. The most used 5,120 of the 10,240 experts do 85% of
  the expert work ([EXP-0009](EXP-0009-expert-profile.md)), so a RAM copy of the right experts needs few reads, also
  with little free RAM.

## The change

- **The loan.** A prompt borrows VRAM slots for its buffers (387 for a short prompt, 1,181 for 4,096 tokens here). Their
  experts were the most used ones, and the RAM copy did not hold them: the refill after the prompt read them from the
  file. Now each of them takes the RAM place of the least useful expert before the prompt starts (a copy from the card).
- **The follower.** While an answer is written, the most used experts that only the file has take the places of the
  least used ones: at most 64 at a time, read by one background thread. The order is the "heat": the counts of the
  adaptive tier, with a longer memory (a factor of 0.95 for each round). A prompt gives its routing half of the heat.
  Before the first text, the order is that of the expert profile.
- **Experts on the way.** While the thread reads an expert, the adaptive tier does not choose it: the expert has no VRAM
  slot until it has its place in the RAM copy.
- **The reads.** Each copy of an expert out of the model file is a buffered `ReadFile` call on Windows, as the
  read-ahead of [EXP-0025](EXP-0025-read-ahead.md) does. No page of the mapped file enters the working set for these
  copies, so the release of the prompt's pages ([EXP-0023](EXP-0023-prompt-release.md)) is not needed and is removed.
- **The pages of the CPU pool.** Since [EXP-0027](EXP-0027-same-bits-ports.md) the pool reads the experts outside the
  RAM copy from the mapped file. Their pages stayed in the working set, where Windows does not count them as free RAM.
  The follower's thread now gives them back after each round (with `STRATA_FILE_RELEASE=1`). They stay in the file
  cache.
- The rules are in `strata/core/ram_copy_rules.hpp` (no GPU, no source), with a CPU test (`ram_copy_rules_test`).
  `FileExpertSource::vacate` and `occupy` change the owner of a place in two steps: no index entry points at bytes that
  change.
- `Prefill::on_routes` reports the routing of each prompt chunk as counts. The path that streams all experts (prompts of
  1,024 tokens or more) did not report it before: its routing stays on the GPU. A kernel now writes 1 KB for each layer
  into memory that the path does not use otherwise.

## Setup

- RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11, AC power. Qwen4-35B-A3B UD-IQ4_XS
  ([models.md](models.md)). A: the daily build of `8c45a3014`. B: this change.
- The run config of [docs/RUN.md](../docs/RUN.md) at 256K, on a warm server.
- `vaga/bench_warm.py --mixed`: each request has a text of another kind (prose, C++, docs, Python, JSON, CUDA). The
  older warm benchmark repeats one text, so its caches hold the right experts after the first request.
- For the starts with less free RAM, the script held RAM (`--free-start-gib`).
- Other programs worked on the machine at times. The tools find such runs and repeat them (docs/BENCHMARK.md).

## Results [V]

### One-shot runs with about 24 GiB of free RAM at the start

`vaga/bench.py`: a 4,096-token prompt and 256 written tokens, 3 + 3 runs in the order A, B, B, A, A, B.

| | A: before | B: this change | Change (95% range) |
|---|---:|---:|---:|
| Read speed (tok/s) | 1,262 | 1,861 | +47.3% (+39.7 to +55.3%) |
| Write speed (tok/s) | 54.2 | 54.2 | +0.4% (−5.3 to +5.3%) |
| Lowest free RAM (GiB) | 2.6 to 2.9 | 4.4 to 4.6 | |
| Peak working set (GiB) | 16.2 to 16.5 | 14.8 to 14.8 | |

- The prompt is faster because the refill of the borrowed slots takes 94 to 96 ms from the RAM copy. From the file it
  took 1,020 to 4,236 ms.
- Each build repeats its own text, and the two texts differ from token 12 on: other experts run on the GPU.

### The warm server with 20.5 GiB of free RAM at the start

A first comparison with the same six texts and a second, short turn after each of them (sessions A, B, B, A):

| | A: before | B: this change |
|---|---:|---:|
| Experts read from the file in a verify window, first turns | 66.6, 68.5 | 15.6, 16.1 |
| The same, second turns | 59.0, 56.0 | 2.5, 3.0 |
| Time to the first token, first turns (ms) | 4,248, 5,199 | 2,268, 2,536 |
| The same, second turns (ms) | 2,327, 2,558 | 587, 608 |
| Read speed (tok/s) | 1,130, 840 | 1,890, 1,703 |
| Write speed (tok/s) | 66.3, 61.8 | 69.8, 61.8 |

The comparison of the daily build with all changes of these days is in [EXP-0030](EXP-0030-dflash2.md).

### Checks

- About 9,700 experts of the RAM copy were compared with the model file, 4 times, after up to 5,403 moves: no
  difference.
- A review of the first version found a rare fault: an expert that the thread still read could enter a VRAM slot and
  leave it again, and then got a second place. A test build with a slow reader (3 s for each group of moves) showed it:
  two experts got a second place, and the engine stopped with `an adaptive refill failed`. The rule "experts on the way"
  is the fix. With the same slow reader, the fixed version made 1,791 moves: no second place, and no wrong byte in 8,646
  compared experts.
- `file_expert_source_test` on the GPU and the CPU tests pass.

## The choice of the constants

The routing of six texts (4,096-token prompts, 512-token answers) and of a short second turn after each was recorded:
1,571 windows. A simulation of both tiers replayed it. File reads for each window, the mean of the long answers:

| RAM copy | Fixed (before) | Loan only | Follower, no prompt share | Follower |
|---|---:|---:|---:|---:|
| 7,900 experts (12.5 GiB) | 24.2 | 33.3 | 7.3 | 3.4 |
| 6,600 experts (10.5 GiB) | 64.2 | 55.7 | 16.1 | 12.5 |
| 5,600 experts (8.9 GiB) | 94.9 | 76.2 | 28.9 | 25.0 |

- The constants change little around the chosen values: a prompt share of 0.25 to 0.9, a memory factor of 0.9 to 0.98
  and a minimum gain of 0 to 5 all give 12.3 to 13.0 reads with 10.5 GiB. More than 64 moves at a time help only if a
  read takes less than 0.8 ms.
- **The prompt's routing does not help the VRAM slots.** The best fixed set of 1,610 experts for each answer holds 60 to
  70% of its experts, and the adaptive tier reaches the same share. The set that the prompt's routing would choose holds
  only 26 to 39%: an answer uses other experts than its prompt. Thus the seed of the VRAM tier from the prompt (upstream
  v0.2.37, `async_promo.hpp`) is not ported.

## Conclusion

- Keep the change. It needs no switch. The output can change as it does with another amount of free RAM: the times of
  the swaps change, so other experts run on the GPU (decisions D-014 and D-015).
- The RAM copy still does not give RAM back when another program needs it. That is the next step (docs/ROADMAP.md).

## Switches added

None. The constants of the experiment had switches for one day; they are removed (decision D-009).
