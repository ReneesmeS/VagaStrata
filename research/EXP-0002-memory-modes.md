# EXP-0002: Memory modes on 8 GB of VRAM and 32 GB of RAM

- **Date:** 2026-12-04
- **Status:** done
- **Question:** Which expert memory mode of Strata fits the test laptop, and how fast is it?
- **Result:** Only the RAM copy mode (`--resident-experts`) is both stable and fast.

## Setup

- RTX 5060 Laptop GPU 8 GB, 32 GB DDR5-5600, Windows 11 with an automatic page file.
- About 20 GB of RAM free before the start. Qwen4-35B-A3B UD-IQ4_XS. The experts are about 16.6 GB.
- Strata v0.2.25 with upstream PR #7790, int8 KV cache, 256K context unless noted.

## Results

| Mode | Result [V] |
|---|---|
| `--mmap-experts` | Works, but slow: 7 to 11 tok/s write. Each token copies 560 to 700 MB of experts from the file at about 5 GB/s. |
| Default arena (all experts pinned in RAM) | Fails. Windows does not pin 16 GiB; then the GPU reports no free memory. |
| `--resident-experts` (RAM copy) | Works. 14.9 GiB of experts in page-locked RAM; 4 GiB of RAM always stays free. |
| `--kv-resident 20480` (KV in pinned RAM) | Gives 1,817 expert slots instead of 241, but the RAM guard stopped the run at 256K. |
| `--kv-grow` | Not available in this mode: it needs every expert in RAM. |

VRAM for the draft layer [V]:

- The draft layer, the output head and a working expert cache need about 2.33 GiB of free VRAM.
- At 256K with the int8 KV cache, only about 1.63 GiB is free. The engine then removes the draft layer.
- `STRATA_MTP_KEEP=1` keeps the draft layer. The expert cache then has only about 70 slots.

Server memory [V]:

- The default conversation cache takes up to 8 GiB of RAM. Then Windows cannot page-lock the RAM copy, and the
  engine stops with `pinned-memory-exhausted`. `--conversation-cache-mib 0` prevents this.
- On a later day, a one-shot run stopped with `pinned-memory-exhausted` although 21.9 GiB of RAM was available.
  The log said that only 0.8 GiB of the Windows commit limit was left. The commit limit was 35.5 GB
  (31.4 GB of RAM and a 4.3 GB automatic page file). See [EXP-0005](EXP-0005-sync-0.2.27.md).

## Conclusion

- Use `--resident-experts --conversation-cache-mib 0` on a 32 GB Windows machine.
- The speed depends on the free RAM at start: the RAM copy holds as many experts as fit in free RAM minus 4 GiB.
- The commit limit can stop the engine before the RAM is full. A larger fixed page file raises the limit.
  Windows writes to the page file only when RAM runs short. [E]

## Next step

- Test a fixed page file (for example 16 GB) for commit-limit failures. This is a system setting.

## Addition (2026-12-09)

- The default arena failed because it page-locked all 16 GiB. With `STRATA_ARENA_PIN_GIB=N`, the engine page-locks at
  most N GiB and locks the rest in the working set. On the 256K run config, the arena with 12 GiB pinned by need
  (`STRATA_PIN_BY_NEED=1`) wrote 18.1% faster and read 30.2% faster on the warm server than the RAM copy mode, with a
  little more free RAM ([EXP-0021](EXP-0021-cpu-expert-path-profile.md)).
