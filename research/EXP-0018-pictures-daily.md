# EXP-0018: Pictures in the daily setup

- **Date:** 2026-12-06
- **Status:** done: both daily run configs read pictures (the elastic CPU reader, 60 s idle time)
- **Question:** Does the daily server read pictures after the port of the upstream reader fix, and what does the
  loaded picture reader cost?
- **Result:** Yes. The answers are correct, a picture takes 4.6 to 6.6 s when the reader must start and 1.4 s from
  the cache, and a reader that cannot start no longer stops anything. While the reader is loaded (idle), the write
  speed is 8.8% lower and the read speed about 3% lower. The reader uses no CPU and no GPU memory; [E] the cost comes
  from its 0.98 GiB of RAM, which the file cache gives up.

## Setup

- VagaStrata `762d782eb` with the ports `f9f5e3599` and `ab98cf3af` (upstream, Niko1221). RTX 5060 Laptop GPU 8 GB,
  Intel Core Ultra 7 251HX, 32 GB DDR5-5600, Windows 11. Qwen4-35B-A3B UD-IQ4_XS with `mmproj-F16.gguf`.
- The daily 256K run config with a `vision` section: the CPU reader (`"gpu": false`), `"elastic": true`. Free RAM at
  the start: 22.7 to 23.0 GiB (large programs closed).
- Pictures: the test picture of [EXP-0014](EXP-0014-pictures.md), and `shapes.png`, `code4217.png` and `big1024.png`
  of `terminal/tools/qwen35/pictures`.

## Results [V]

**The ports.** `f9f5e3599` (the server: no reader when pictures are off; the reader comes from the engine in use; a
reader that cannot start never stops the engine) applied without a conflict. `ab98cf3af` (its tests) changed a test
file of upstream's `.strata` picture work, which we do not have; that file is removed again. `py-serve`: 2,243 passed,
2 failed: `test_server_script_mode.py` (known) and `test_parser_long_values.py`, a timing test that also passed when it
ran alone. The new `test_vision_never_blocks_5266.py`: 10 of 10.

**The server** with the `vision` section: `vaga/server_check.py` 7 of 7 (the 31K-token prompt at 1,155 tok/s).

**Pictures:**

| Picture | Time | Answer |
|---|---:|---|
| EXP-0014 test picture, first (the reader starts) | 6.6 s | "STRIX 42", "Price: 17.50 EUR", the shapes and their colors: correct |
| the same picture again (from the cache) | 1.4 s | the same, correct |
| `shapes.png` (the reader starts) | 4.9 s | a red circle, a blue square ...: correct |
| `code4217.png` (the reader starts) | 4.6 s | "CODE 4217" above a red square and a blue circle: correct |

The reader: 0.98 GiB of RAM, 12 threads, 0.0% CPU when idle and during text requests (measured over 30 s and 18 s),
no GPU memory (Windows counters).

**A reader that cannot start** (a reader path that does not exist): the server started and answered text (HTTP 200).
The picture request got HTTP 503: "the image encoder failed to start: [WinError 2] ...; the next request restarts it".
Text after it: HTTP 200.

**Speed with the loaded reader.** One server; phases N, L, L, N, N, L of 4 text requests each (about 2,000 prompt
tokens, 128 written tokens, thinking off). In an L phase the reader was loaded and idle the whole time; in an N phase
it was not running. The order cancels a steady drift (heat).

| Phase | 1 N | 2 L | 3 L | 4 N | 5 N | 6 L |
|---|---:|---:|---:|---:|---:|---:|
| Write (tok/s) | 51.9 | 46.4 | 45.9 | 51.0 | 48.8 | 46.0 |
| Read (tok/s) | 1,048 (first request cold: 613) | 1,156 | 1,159 | 1,185 | 1,184 | 1,150 |
| Lowest free RAM (GiB) | 4.62 | 3.60 | 3.55 | 4.46 | 4.39 | 3.40 |

- Write: 50.6 tok/s without the reader, 46.1 with it: −8.8%. Each L phase was slower than each N phase.
- Read (without the cold first request of the session): about 1,187 against 1,155 tok/s: about −3%.
- [E] The cause is RAM, not CPU: the reader takes 0.98 GiB, and Windows gives up about as much of its file cache.
  The engine then reads more of the experts outside the RAM copy and of the n-gram table from the SSD
  ([EXP-0017](EXP-0017-shared-gpu-memory.md): 1 GiB of RAM copy changed the write speed by 19%).

## Conclusion

- Pictures work in the daily setup with the elastic CPU reader, and a reader fault cannot stop the engine.
- With `"elastic": true`, the reader costs nothing until the first picture. After a picture, it costs about 9% of the
  write speed until it stops (`elastic_idle_s` without a picture, 120 s in RUN.md). A shorter idle time makes this
  window shorter; each restart costs about 2.3 s on the next picture.

**The daily setup** (chosen on 2026-12-06): both daily run configs (256K and 128K) have the `vision` section with the
CPU reader, `"elastic": true` and `"elastic_idle_s": 60` (the 120 s of the first test made the 9% window two minutes
long). Check with a copy of each config: the test picture gave a correct answer in 6.9 s (256K) and 5.9 s (128K), the
reader start included, and the reader stopped by itself about 60 s after the picture.

## Next step

- None for pictures. The cost of the loaded reader comes from RAM: see "More experts in the RAM copy"
  (docs/ROADMAP.md, "Next").

## Switches added

- None.
