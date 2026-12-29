# VagaStrata

VagaStrata is a fork of [Strata](https://github.com/Niko1221/Strata) for fast local inference on a laptop with an
8 GB RTX 50 GPU and 32 GB of RAM. It runs the models that are chosen for that machine: MoE, dense and looped models.
The current model is Qwen4-35B-A3B. Until version 2026.12.4 the fork was named StrixStrata.

**Status:** a research fork for one machine class: NVIDIA GPUs and Windows. The engine builds one model family now;
[docs/NEW_MODEL.md](docs/NEW_MODEL.md) tells how to add a model. It has no installer and no support.

## What it does

- It runs Qwen4-35B-A3B from Unsloth's GGUF files. Most experts and the KV cache stay in RAM, the VRAM holds about
  2,500 of the most used experts, and the CPU and the GPU share the work.
- On Windows, it gives RAM back when other programs need it, and takes it again later.
- It reads the GGUF files in place. Upstream first writes a copy of the model file (about 20 GB).
- It serves an OpenAI-compatible and an Anthropic-compatible API and a chat page (the server of upstream Strata).
- It reads pictures with the model's vision encoder on the CPU (`vagastrata-vision.exe`).
- It records each measurement in [`research/`](research/README.md).

## Speed

Measured on 2026-12-28 with an RTX 5060 Laptop GPU 8 GB, an Intel Core Ultra 7 251HX, 32 GB DDR5-5600 and Windows 11.
Model: Qwen4-35B-A3B UD-IQ4_XS, through the API server with the run config of [docs/RUN.md](docs/RUN.md): 256K context,
the int8 KV cache in page-locked RAM (`--kv-resident 20480`), the DFlash2 drafter, greedy. Each request has a prompt of
about 4,100 tokens of another kind (prose, C++, documents, Python, JSON, CUDA) and 256 written tokens.

| Free RAM at the start | Write speed (tok/s) | Read speed (tok/s) | Lowest free RAM | Source |
|---|---:|---:|---:|---|
| 23.5 GiB | 100 | 2,529 | 4.1 GiB | [EXP-0034](research/EXP-0034-engine-round-0.2.44.md) |
| 18 GiB | 66 | 2,001 | 3.7 GiB | [EXP-0034](research/EXP-0034-engine-round-0.2.44.md) |

- Before the two newest options of the run config (`--vram-physical` and `--lookup-max-t 12`), the server wrote 79 tok/s
  and read 2,194 tok/s with 20.5 GiB of free RAM at the start (2026-12-22,
  [EXP-0032](research/EXP-0032-ram-copy-gives-back.md)).
- On the same words, with 20.5 GiB of free RAM at the start, the build of 2026-12-21 wrote 64.9 tok/s and read 833
  tok/s. The build of 2026-12-22 wrote 80.3 and read 2,165 tok/s ([EXP-0030](research/EXP-0030-dflash2.md)).
- The DFlash2 drafter writes about 6% faster on average than the model's own draft layer: more on code and JSON, less on
  prose. It does not change the quality (EXP-0030).
- Upstream's engine 0.2.37 had the same speed on this laptop, within the noise (2026-12-22, without the two newest
  options, [EXP-0031](research/EXP-0031-upstream-0.2.37.md)).
- The speed depends on the free RAM: the more experts the RAM copy holds, the faster the engine writes. When another
  program needs RAM, the server gives a part back and writes more slowly (EXP-0032).
- For 60 s after a picture, while the picture reader is loaded, the write speed is about 9% lower
  ([EXP-0018](research/EXP-0018-pictures-run-config.md)).

Against llama.cpp b12974 on the same laptop (2026-12-04, the same one-shot method for both engines, a 4,096-token
prompt): write 42.2 against 32.3 tok/s, read 707 against 170 tok/s
([EXP-0008](research/EXP-0008-engines-balanced.md)). Newer llama.cpp builds (b13085 or later) are not measured yet.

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
| `terminal/tools/` | Model tools: the pack, the drafters, the expert profile, the tokenizer |
| `terminal/strata_control/` | 21 small files of upstream's Control code that the server uses |
| `vaga/` | The tools of this fork: build, benchmark, quality checks and the upstream digest |
| `tools/` | Development checks: CUDA register spills, the settings register, links |
| `docs/` | The documents |
| `research/` | Experiments and results |

## Credits and license

- MIT license (see [LICENSE](LICENSE)). Strata is by Niko1221 and the Strata contributors. The VagaStrata changes:
  Copyright (c) 2026 Khaki Khameleon.
- The in-place reading of the GGUF files comes from upstream pull request #7790 (cdhcrs and co-authors).
- The first fix of the QSA prompt kernels came from upstream pull request #7835 (wedonotuse).
- The DFlash2 drafter is a port of upstream commit `61c21fece` (ferstar, with work of Noir-Lime and li-yifei). Its model
  file is by RadixArk (Apache-2.0) and is a separate download.
- The shorter decode of the IQ4_XS rows on the CPU comes from [Basalt](https://github.com/jesdga95/basalt) (pull request
  #2526 by larryllr, MIT).
- Notices of third-party code are in [`notices/`](notices/) and in `engine/third_party/*/`.
