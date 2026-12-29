# EXP-0034: The engine changes of the review of v0.2.44, `--vram-physical` and longer copy windows

- **Date:** 2026-12-28
- **Status:** done
- **Result:** The new engine writes the same probabilities as the old one, bit for bit, and it is not slower.
  `--vram-physical` puts 2,472 instead of 2,001 experts in VRAM: write +5.4%, read +4.5%. Copy windows of 12 tokens
  write file edits about 5% faster.
- **Question:** Does the engine of the branch pass rule 5 of [AGENTS.md](../AGENTS.md)? Are the two new options worth
  it?

## Setup

RTX 5060 Laptop 8 GB (the display is on the integrated GPU), Core Ultra 7 251HX, 32 GB RAM, Windows 11, UD-IQ4_XS, the
run config of [RUN.md](../docs/RUN.md) at 256K. Each session started with 23 to 24 GiB of free RAM and had a RAM copy of
13.06 GiB.

- **Speed:** `vaga/bench_warm.py --mixed`: 6 texts of 4,096 tokens, 256 tokens written for each, balanced order. All
  sessions wrote the same words (`STRATA_FOLLOW_DIR`). Data: `data/bench_warm.jsonl`, labels `exp34-*`.
- **Quality:** `vaga/yardstick.py` with the int8 KV cache and 1,500 experts on the GPU.

## The new engine against the old one [V]

| | Sessions | Write (tok/s) | Read (tok/s) |
|---|---:|---:|---:|
| Old engine | 3 | 90.3 | 2,443 |
| New engine | 3 | 94.0 | 2,436 |
| Change (95% range) | | +4.1% (-3.4 to +11.6) | -0.3% (-0.7 to +0.1) |

- 4,995 positions of 5 texts through the decode windows: the two result files are identical, byte for byte.
- 20 prompts through the prompt path: top-1 100%, KL 0 over the whole vocabulary.

## `--vram-physical` [V]

| | Experts in VRAM | Write (tok/s) | Read (tok/s) |
|---|---:|---:|---:|
| Without | 2,001 | 95.2 | 2,428 |
| With | 2,472 | 100.2 | 2,537 |
| Change (95% range, 3 + 3 sessions) | | +5.4% (+4.7 to +6.0) | +4.5% (+3.5 to +5.4) |

- **A long prompt:** 71,026 tokens at 2,840 and 2,873 tok/s, without it at 2,798 and 2,821. The engine warns at the
  start that a long prompt can read experts from the file. That cost nothing here.
- **Another program on the GPU** (a CUDA test in a loop, about 0.3 GiB): one of the answers beside it fell from about
  170 to 127 tok/s, the next one had 161. Without the option, they fell from about 158 to 127 and 144. Nothing ended.
- Not tested: a program that needs more VRAM than the 404 MiB that stay free, for example a game. Windows can then move
  GPU memory to the RAM.

## Longer copy windows (`--lookup-max-t`) [V]

Six edits of source files ("rename this, write the whole file again"), 564 to 1,600 tokens each, one session for a
value.

| | Mean write speed of the edits (tok/s), each session |
|---|---|
| Windows up to 8 | 152.0, 150.5, 155.8, 154.7 |
| `--lookup-max-t 12` | 159.9, 161.2 |
| `--lookup-max-t 16` | 156.5 |

- 12 is about 5% faster than 8 on edits. 16 is not better than 12.
- On the mixed texts, both options together write 99.8 and read 2,529 tok/s (2 sessions, 23.5 GiB of free RAM at the
  start, the lowest free RAM 4.1 GiB). Against the old engine: write +10.0% (95% range -1.2 to +21.2, 2 + 2 sessions),
  read +3.4%.
- The first runs with the option had no effect: `--draft-cap 8` limited the copy windows too. It limits only the
  windows of the drafter now.

## A start with 18 GiB of free RAM [V]

The benchmark held the other RAM (`--free-start-gib 18`). The RAM copy then has 7.6 instead of 13.1 GiB of experts, so
more experts come from the file. Both options together, against neither, 2 + 2 sessions:

| | Write (tok/s) | Read (tok/s) |
|---|---:|---:|
| Without | 60.1 | 1,732 |
| With | 66.1 | 2,001 |
| Change (95% range) | +10.0% (+3.1 to +17.0) | +15.6% (+9.8 to +21.3) |

- 71,026 tokens in one prompt: 2,625 and 2,703 tok/s with the options, 2,615 and 2,662 without.
- Three edits of files: 98.6 tok/s on average with the options, 87.9 without.
- The lowest free RAM was the same (3.7 GiB).

## The picture reader [V]

22 tables of random codes, drawn as pictures of 304 to 784 pixels: how many codes does the model read?

| Pictures | Codes | Old reader | New reader |
|---|---:|---:|---:|
| With transparency (2) | 65 | 0 | 60 |
| Without (20) | 1,371 | 1,298 | 1,295 |

The new reader is much better on pictures with transparency, and equal on the others, with up to 14% fewer tokens.

## Next step

Both options are in the run config of RUN.md (decision D-030). A test with a game beside the engine is open.
