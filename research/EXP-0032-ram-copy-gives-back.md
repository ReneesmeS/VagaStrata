# EXP-0032: The RAM copy gives RAM back

- **Date:** 2026-12-22
- **Status:** done
- **Result:** Yes. Another program took 6 GiB beside the server. The engine gave 5.1 GiB back within the same seconds,
  3.35 GiB stayed free, and Windows wrote nothing to the page file. The server went on with answers at 57 to 66 tok/s.
  When the program ended, the copy grew again. The speed without another program does not change.
- **Question:** The RAM copy of the experts was one page-locked block for the whole life of the engine. When another
  program needed RAM after the start, Windows wrote other programs' memory to the page file. Can the engine give RAM
  back while it runs, and take it again later?
- **Hypothesis:** The experts are in the model file too, so a part of the copy can go at any time without a write. The
  follower of [EXP-0028](EXP-0028-ram-copy-follows-the-use.md) then brings the most used experts back into the rest.

## When does Windows write to the page file? [V]

A second program took ordinary RAM in steps of 256 or 512 MiB. A sampler read the free RAM and the pages written to the
page file (the Windows counter `Pages Output`).

| Running beside it | Limit below which the engine gives RAM back | Lowest free RAM (GiB) | Written to the page file |
|---|---:|---:|---:|
| Nothing | | 1.65 | 7 MiB, the first at 1.67 GiB free |
| The server (17 GiB locked) | 2.5 GiB | 2.43 | 540 and 828 MiB (6 GiB taken) |
| The server | 3.0 GiB | 2.96 | 534 MiB (5 GiB taken) |
| The server | 3.5 GiB | 3.39 | 0 |
| The server | 4.0 GiB | 3.93 | 0 |

So with much locked memory, Windows starts at about 3 GiB of free RAM. The limit is 3.5 GiB.

## The change

- The RAM copy is page-locked in pieces of 1 GiB (Windows). Locking a piece takes 230 ms, freeing it 85 ms.
- Below 3.5 GiB of free RAM, the engine frees the pieces whose experts are used least, as many as are missing. The last
  piece stays.
- With 6 GiB of free RAM or more, it locks one more piece between two requests, and the background thread fills it with
  the most used experts that only the file has. After a piece went back, it waits 20 s first. The start leaves 5 GiB
  free (before: 4.25 GiB), and so does each new piece. Thus a start with little RAM no longer means a small copy for the
  whole session.
- The engine looks at the free RAM ten times a second while the server waits for a request, and at each round of the
  adaptive tier while an answer is written. No extra thread is needed: the main thread waits for the next request with a
  time limit.
- With little free commit memory, Windows refuses a page-locked allocation and keeps its charge
  ([EXP-0011](EXP-0011-commit-double-charge.md)). A piece is then ordinary memory that is registered with the driver
  afterwards. This happens when other programs have taken much of the commit limit before the start.
- It needs `--adapt-async 1` and `STRATA_FILE_RELEASE=1`, as in the run config of docs/RUN.md.
  `STRATA_RESIDENT_HEADROOM_GIB` and `--resident-budget-gib` keep their meaning: they set the free RAM at which the copy
  grows, and its largest size.
- The rules are pure functions in `strata/core/ram_copy_rules.hpp` with a CPU test.

## Results [V]

### Another program takes 6 GiB

The run config with DFlash2, about 23.4 GiB of free RAM at the start. The program took 256 MiB every 0.15 s and wrote to
each page. Each answer has a prompt of about 3,000 tokens and 160 written tokens.

| Phase | Lowest free RAM (GiB) | Written to the page file (MiB) | RAM copy (GiB) | Write (tok/s) |
|---|---:|---:|---:|---:|
| Before | 5.49 | 0 | 13.1 | 58.6, 84.3 |
| The program takes 6 GiB, the server waits | 3.35 | 0 | 13.1 to 8.0 | |
| Two answers beside it | 3.50 | 5.5 | 8.0 | 57.4, 65.5 |
| 28 s after it ended | 5.71 | 0 | 8.0 to 12.0 | |
| Two answers after that | 6.56 | 0 | 12.0 | 81.2, 75.8 |

With 20.5 GiB of free RAM at the start, there was also little free commit memory: one or two of the 11 pieces were
registered. The program took 5 GiB (one run of each build):

| Build | Lowest free RAM (GiB) | Written to the page file while the program took the RAM (MiB) | RAM copy (GiB) | Write before it, beside it (tok/s) |
|---|---:|---:|---:|---:|
| This change | 3.27 | 0 | 10.2 to 5.0 | 44.4, 41.9 |
| A test build that stands still for 1.2 to 1.5 s after each answer | 3.07 | 648 | 10.3 to 6.0 | 45.5 and 63.2, 46.7 and 45.0 |

The whole run of the first row wrote 12 MiB to the page file. The test build compared bytes while the program started.
So the engine must react within a fraction of a second.

### The speed of the warm server

Two comparisons with `vaga/bench_warm.py --mixed`, DFlash2, the same words, sessions A, B, B, A:

| Free RAM at the start | Build | Write (tok/s) | Read (tok/s) | RAM copy (GiB) | Lowest free RAM (GiB) |
|---|---|---:|---:|---:|---:|
| about 24.5 GiB | before | 97.7 | 2,419 | 13.1 | 5.2 to 5.3 |
| about 24.5 GiB | this change | 95.7 | 2,412 | 13.1 | 5.2 to 5.3 |
| 20.5 GiB | before | 80.0 | 2,230 | 10.9 | 3.1 to 3.2 |
| 20.5 GiB | the first version | 78.7 | 2,194 | 10.1 | 3.5 to 3.7 |

- The differences are within the noise (write −2.1%, 95% range −17 to +13%; and −1.6%).
- With 20.5 GiB, the build before wrote about 330 MiB to the page file in each session, also without another program,
  and the first version about 5 MiB. The first version had one block at this start (little free commit), so this gain
  comes from the 5 GiB that the start leaves free.

### Checks

- After each request, a test build compared every 16th expert of the RAM copy and of the VRAM with the model file, while
  pieces went and came, also registered ones: about 2,900 comparisons with the first version and 2,200 with the fixed
  one, no difference.
- Two run configs without `--adapt-async` (the blocking adaptive tier) had the same check with every 8th expert: about
  9,500 comparisons after seven answers, no difference. There, the RAM copy changes only when a prompt borrows slots,
  and it does not give RAM back.
- A review of the first version found six points. The main one: with little free commit memory the copy was still one
  block, and nothing went back. All are fixed. The table of the limits and the comparison at 20.5 GiB are from the first
  version. The same comparison with the fixed version was stopped, because the test machine had too little free memory.
- `file_expert_source_test` on the GPU adds a piece, reads an expert from it on the card, frees the first piece, and
  exchanges an expert with the VRAM after that. The CPU tests pass (187 passed, 10 skipped).
- The run config with pictures: a picture, text and code were answered correctly with DFlash2.

## Conclusion

- Keep the change. The server is a good neighbour now: it uses the RAM that other programs do not need.
- It does not look at the free RAM while it reads a prompt, because the GPU then reads the copy without a pause. A long
  prompt can take 10 s or more.
- The engine frees RAM only below 3.5 GiB. A program that asks Windows for the free RAM at its start sees 3.5 to 5 GiB.

## Switches added

None.
