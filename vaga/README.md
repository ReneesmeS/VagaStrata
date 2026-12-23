# vaga/

This folder holds the tools of this fork. Upstream does not have this folder.

| File | Purpose |
|---|---|
| `build.cmd` | Build the engine for one shape and one GPU type ([docs/BUILD.md](../docs/BUILD.md)) |
| `local.cmd` | Your local settings, for example `VAGA_CUDA`. Git ignores this file. |
| `bench.py` | Measure the engine ([docs/BENCHMARK.md](../docs/BENCHMARK.md)) |
| `bench_compare.py` | Compare two labels: the median speeds, the change and its 95% range |
| `bench_warm.py` | Compare two setups on a warm server: sessions in a balanced order, several requests in each, and the 95% range of the change |
| `bench/prompt.txt` | The fixed benchmark prompt. Do not change it. |
| `upstream_digest.py` | List the upstream releases and commits after the last review (the "Reviewed up to" row of `research/upstream.md`), with the files that each commit changes, and the pull requests to watch ([docs/UPSTREAM.md](../docs/UPSTREAM.md)) |
| `bench_ab.py` | Compare two setups in a balanced order (A, B, B, A, A, B) |
| `server_check.py` | Check a running server: effort levels, a known answer, a long prompt |
| `quality_check.py` | Compare the answers of two engines on 8 chat prompts (near-tie test); `--a-set-arg` and `--b-set-arg` change a copy of a run config |
| `repeat_check.py` | Ask one server the same prompt several times: are the tokens and log probabilities repeatable? |
| `test_cpu.cmd` | Build and run the CPU tests of the engine: the CPU kernels against ggml, bit for bit ([docs/BUILD.md](../docs/BUILD.md)) |
| `build_vision.cmd` | Build the picture reader `vagastrata-vision.exe` (`build\vaga-vision\bin`) |
| `yardstick.py` | Upstream's quality yardstick: top-1 agreement, KL and perplexity on 5 texts against a reference run |
