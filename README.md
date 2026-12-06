# VagaStrata

VagaStrata is a fork of [Strata](https://github.com/Niko1221/Strata) for fast local inference on a laptop with an
8 GB RTX 50 GPU and 32 GB of RAM. It runs the models that are chosen for that machine: MoE, dense and looped models.
The current model is Qwen4-35B-A3B. Until version 2026.12.4 the fork was named StrixStrata.

**Status:** a research fork for one machine class: NVIDIA GPUs and Windows. The engine builds one model family now;
[docs/NEW_MODEL.md](docs/NEW_MODEL.md) tells how to add a model. It has no installer and no support.

## What it does

- It runs Qwen4-35B-A3B from Unsloth's GGUF files. Most experts stay in RAM, and the CPU and the GPU share the work.
- It reads the GGUF files in place. Upstream first writes a copy of the model file (about 20 GB).
- It serves an OpenAI-compatible and an Anthropic-compatible API and a chat page (the server of upstream Strata).
- It reads pictures with the model's vision encoder on the CPU (`vagastrata-vision.exe`).
- It records each measurement in [`research/`](research/README.md).

## Speed

Measured on 2026-12-06 with an RTX 5060 Laptop GPU 8 GB, an Intel Core Ultra 7 251HX, 32 GB DDR5-5600 and Windows 11.
Model: Qwen4-35B-A3B UD-IQ4_XS. Version 2026.12.4 through the API server: 256K context, int8 KV cache, the draft
layer, greedy, about 22.5 GiB of free RAM at the start.

| Request | Write speed (tok/s) | Read speed (tok/s) | Source |
|---|---:|---:|---|
| a 4,139-token prompt, 128 written tokens (3 sessions of 6 requests) | 46.4 | 1,104 | [EXP-0017](research/EXP-0017-shared-gpu-memory.md) |
| a prompt of about 2,000 tokens, 128 written tokens | 50.6 | about 1,190 | [EXP-0018](research/EXP-0018-pictures-daily.md) |
| a 31,263-token prompt | | 1,070 to 1,155 | EXP-0017, EXP-0018 |

- The speed depends on the free RAM: the more experts the RAM copy holds, the faster the engine writes
  (1 GiB more gave +19%, EXP-0017).
- For 60 s after a picture, while the picture reader is loaded, the write speed is about 9% lower (EXP-0018).

Against llama.cpp b12974 on the same laptop (2026-12-04, the same one-shot method for both engines, a 4,096-token
prompt): write 42.2 against 32.3 tok/s, read 707 against 170 tok/s
([EXP-0008](research/EXP-0008-engines-balanced.md)). Newer llama.cpp builds are not measured yet.

## Quick start

1. Build the engine: [docs/BUILD.md](docs/BUILD.md).
2. Prepare the model and start the server: [docs/RUN.md](docs/RUN.md).
3. Measure a build: [docs/BENCHMARK.md](docs/BENCHMARK.md).

## Documents

| Document | Content |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | The plan: now, next and later |
| [CHANGELOG.md](CHANGELOG.md) | The changes of each version |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | The known limits and their causes |
| [docs/DECISIONS.md](docs/DECISIONS.md) | The decisions about the direction, with their reasons |
| [docs/BUILD.md](docs/BUILD.md) | Build the engine |
| [docs/RUN.md](docs/RUN.md) | Prepare the model and run the server |
| [docs/BENCHMARK.md](docs/BENCHMARK.md) | Measure and compare builds |
| [docs/UPSTREAM.md](docs/UPSTREAM.md) | Follow upstream and port its useful commits |
| [docs/NEW_MODEL.md](docs/NEW_MODEL.md) | Try a new model: the path for each kind of model |
| [docs/STYLE.md](docs/STYLE.md) | The writing rules and the glossary |
| [research/](research/README.md) | Experiments, papers and the upstream watch list |
| [AGENTS.md](AGENTS.md) | Rules for coding agents |

## Layout

| Folder | Content |
|---|---|
| `engine/` | The C++/CUDA engine: `src`, `include`, `tests`, `cmake`, `third_party` |
| `terminal/serve/` | The API server and the chat page |
| `terminal/tools/` | Model tools: the pack, the draft layer, the expert profile, the tokenizer |
| `terminal/strata_control/`, `terminal/strata_cli/` | Upstream setup and launcher code. The server still imports parts of it. |
| `vaga/` | The tools of this fork: build, benchmark, quality checks and the upstream digest |
| `tools/` | Development checks: CUDA register spills, the settings register, links |
| `docs/` | The documents |
| `research/` | Experiments and results |

## Credits and license

- MIT license (see [LICENSE](LICENSE)). Strata is by Niko1221 and the Strata contributors. The VagaStrata changes:
  Copyright (c) 2026 Khaki Khameleon.
- The in-place reading of the GGUF files comes from upstream pull request #7790 (cdhcrs and co-authors).
- The first fix of the QSA prompt kernels came from upstream pull request #7835 (wedonotuse).
- Notices of third-party code are in [`notices/`](notices/) and in `engine/third_party/*/`.
