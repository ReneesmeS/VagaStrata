# EXP-0014: Pictures (vision) on this laptop

- **Date:** 2026-12-05
- **Status:** first test done; the daily setup waits for the port of the server's reader commit of v0.2.28 (D-018)
- **Question:** Can the daily server read pictures, and what does it cost in time, RAM and VRAM?
- **Result:** Yes. The picture reader `strata-vision` (Strata's own Qwen vision tower) with the model's `mmproj` file
  read a test picture correctly through the daily 256K config. On the CPU it needs about 2 s per picture and about
  1 GiB of RAM; on the GPU 0.14 s and 1.1 GiB of VRAM, which the 256K config does not have free.

## Setup

- VagaStrata 2026.12.2 (`q4_lite`), the daily 256K run config with the switches of
  [EXP-0013](EXP-0013-upstream-switches.md). RTX 5060 Laptop GPU 8 GB, Intel Core Ultra 7 251HX, 32 GB DDR5-5600,
  Windows 11.
- The picture encoder: `mmproj-F16.gguf` of `unsloth/Qwen4-35B-A3B-GGUF` (899,283,200 bytes, see
  [models.md](models.md)). Its header: projector `qwen3vl_merger`, 27 blocks, width 1152, 16 heads, patch 16,
  picture size 768, merge 2, no DeepStack layers.
- The reader: `terminal/tools/vision` (no llama.cpp inside), built with `vaga\build_vision.cmd` (CUDA on, native
  for this CPU) in 26 s. It supports the projector family `qwen3vl_merger` only, which is the family of this model.
- The run config gets a `vision` section; the server then gives the engine `--vision`:

  ```json
  "vision": {"exe": "<repo>\\build\\vaga-vision\\bin\\strata-vision.exe", "mmproj": "<model folder>\\mmproj-F16.gguf",
             "model": "<model folder>\\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf", "gpu": false,
             "elastic": true, "elastic_idle_s": 120}
  ```

- Test picture: 768 x 512 pixels, the text "STRIX 42" and "Price: 17.50 EUR", a red circle, a blue square and a
  green triangle.

## Results [V]

**The reader alone:**

| Mode | Start | One picture | Memory |
|---|---:|---:|---|
| CPU, no token limit | 2.3 s | 384 tokens in 2.5 s | 1.07 GiB of RAM, 0% CPU when idle |
| CPU, 300 tokens (the server's CPU default) | 2.3 s | 294 tokens in 1.76 s | the same |
| GPU (`--gpu`) | 9.6 s | 384 tokens in 0.14 s | 1,156 MiB of VRAM |

**Through the server** (the daily 256K config, the CPU reader): the answer named both texts, the three shapes, their
colors and their places correctly. The same picture in the next request came from the reader's cache.

**RAM:**

- Without `"elastic": true`, the server starts the reader before the engine, so the engine's RAM copy gets less
  room. With `"elastic": true`, the reader starts with the first picture (2.3 s) and stops after 120 s without one,
  so the engine starts with its full RAM copy.
- During use, the free RAM falls to about 1.5 GiB with or without the reader: Windows fills the engine's 4 GiB margin
  with pages it can drop again (most likely the n-gram table). The reader's 1 GiB came from these pages: the free RAM
  did not fall further, and the page file did not grow (826 MB in use after the tests, 1,096 MB before).
- With the default margin, the RAM guard of `quality_check.StrataServer` (1.5 GiB, AGENTS.md rule 8) stopped the
  server after the first picture. With `STRATA_RESIDENT_HEADROOM_GIB=5`, the test ran to the end (free RAM at least
  1.55 GiB); the RAM copy is then 1 GiB smaller.

**Speed:** not measured fairly yet. Free RAM at idle was 19.9 GiB on this day (21 to 22 GiB before), so the RAM copy
was 12.3 to 13.3 GiB instead of 15 GiB, and all test runs wrote more slowly (26 to 39 tok/s). A comparison of the
write speed with and without the loaded reader needs a run with a lower RAM guard, which needs agreement.

## Conclusion

- Pictures work on this laptop with the CPU reader. A picture costs about 2 s and about 300 tokens of context.
- Use `"elastic": true`: it costs nothing until the first picture.
- Upstream v0.2.28 adds picture support to its separate `.strata` engine, which we do not use, and a server fix for a
  Qwen4 GGUF run with a picture reader (`2bdd134a2`). Port that commit (decision D-018), then put pictures into the
  daily setup and measure the write speed with and without the reader.

## Next step

1. Port the server commit `2bdd134a2` of v0.2.28 (decision D-018). Test the pictures again.
2. Choose the daily setup for pictures: the elastic CPU reader in the daily config, or a separate run config for
   sessions with pictures.
3. Measure the write speed with and without the loaded reader (same server, alternating).

## Switches added

- None. `vaga\build_vision.cmd` builds upstream's reader.
