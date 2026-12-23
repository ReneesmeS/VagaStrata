# AGENTS.md

This file gives the rules for coding agents in this repository. Read it before you change anything.

## The repository

- VagaStrata is a research fork of Strata ("upstream", [Niko1221/Strata](https://github.com/Niko1221/Strata)).
- Its task: fast inference of the models chosen for one laptop class (RTX 50 laptop GPU 8 GB, sm_120, 32 GB RAM,
  Windows 11): MoE, dense and looped models. The current model is Qwen4-35B-A3B (shape `q4_lite`).
- Scope: the CUDA backend and Windows. The engine builds the Qwen4 family now. To add a model, follow
  [docs/NEW_MODEL.md](docs/NEW_MODEL.md); llama.cpp runs the models that the engine does not run.
  The reasons are in [docs/DECISIONS.md](docs/DECISIONS.md) (D-002, D-011).
- The plan is in [docs/ROADMAP.md](docs/ROADMAP.md). The known limits are in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
- The layout is in the [README](README.md#layout).

## Commands

Run the commands from the repository folder. The Python environment is `.venv` (Python 3.12, made with `uv`).

| Task | Command |
|---|---|
| Build the engine | `vaga\build.cmd` (the result is `build\vaga-q4_lite\vagastrata.exe`; see [docs/BUILD.md](docs/BUILD.md)) |
| CPU tests of the engine | `vaga\test_cpu.cmd` (also `vaga\test_cpu.cmd "dot\|quant"`; see [docs/BUILD.md](docs/BUILD.md)) |
| Python checks | `.venv\Scripts\python.exe tools\check --only py-serve` (also `py-tools` and `py-tests`) |
| Benchmark | `.venv\Scripts\python.exe vaga\bench.py --config <run config> --label <label>` |
| Compare two labels | `.venv\Scripts\python.exe vaga\bench_compare.py --a <label A> --b <label B>` |
| Upstream review | `.venv\Scripts\python.exe vaga\upstream_digest.py`, then `git cherry-pick -x <commit>` for each useful commit (see [docs/UPSTREAM.md](docs/UPSTREAM.md)) |

## Rules

1. **Keep the records current.** In the same commit as a change:
   - add a line to [CHANGELOG.md](CHANGELOG.md) under "Unreleased";
   - update [docs/ROADMAP.md](docs/ROADMAP.md): move a finished item to the changelog;
   - update [docs/LIMITATIONS.md](docs/LIMITATIONS.md) and [docs/DECISIONS.md](docs/DECISIONS.md) if the change
     affects them;
   - record each measurement in [research/](research/README.md): an experiment file and `research/data/bench.jsonl`.
2. **Write in the style of [docs/STYLE.md](docs/STYLE.md)** (ASD-STE100): short sentences, one instruction in each
   sentence, the terms of the glossary.
3. **Write only technical facts.** The repository can become public. Do not write personal names, user names,
   e-mail addresses, home folder paths, the names of local files or text from chats. Use placeholders such as
   `<model folder>`, `<pack>` and `<run config 256K>`. Describe the run config of docs/RUN.md, not a personal setup.
4. **Keep the paths of the upstream code that we compile** (decision D-018), so that upstream commits can be
   cherry-picked onto it. Delete what we do not compile or run. Do not merge upstream releases: port the useful
   commits ([docs/UPSTREAM.md](docs/UPSTREAM.md)).
5. **Check a build before it becomes the daily build:**
   - it builds;
   - the checks of decision D-016 for the changed code have no new failures;
   - a benchmark against the current build in the same session (order A, B, B, A; three runs for each case) shows
     that it is not slower;
   - a change that can alter the output has a yardstick measurement (rule 12, decision D-014).
6. **Measure before you claim.** Give each number with its hardware, settings and date. Mark the claims of others
   **[C]** and estimates **[E]**.
7. **A switch for an experiment has a time limit** of about two weeks (decision D-009). Name it in the experiment file.
8. **Protect the test machine.** Run one engine at a time. Before a run, make sure that about 24 GB of RAM is free
   (the engine page-locks up to 16 GiB; with 20.5 GiB free at the start, 3.5 GiB stayed free; EXP-0032).
   `vaga/bench.py` stops the engine when free RAM falls below 1.5 GiB. Other programs can run on the machine: before a
   test, a build or a benchmark, look for running builds and for free CPU, RAM and GPU. The benchmark tools do that
   check, and they repeat a run that other programs disturbed.
9. **Do not change files outside the repository** (run configs, launchers) without the agreement of the person who
   uses the machine.
10. **Commit messages are technical:** what changed and why. Credit upstream authors by user name and pull request.
11. **Protect the hardware** (decision D-012). Download a model one time and record it in `research/models.md`;
    never delete a model and download it again. Read model files in place; do not write copies. Check the free
    disk before a write of more than 1 GB, and keep 15% of the SSD free. Prefer incremental builds and the checks
    that match the change (decision D-016); run the full Python check (about 1 hour, or 10 minutes in parallel parts
    with `--shard`) only after a change to many Python parts (decision D-018). Keep benchmark runs short. A test must
    not write large files: `tools/check` shows what each step wrote, and `terminal/tests/sparse.py` makes a file that
    has only a length (on Windows, Python's `truncate()` writes every zero).
12. **Quality before speed** (decisions D-013 and D-014). A change that can alter the output needs a measurement
    with the yardstick (`vaga/yardstick.py`: top-1 agreement, KL, perplexity) and the agreement of the person who
    uses the machine. Evaluate the numbers with the speed gain: a KL above 0 alone is not a reason to reject.

## Git

- Branches: `main` is the daily build. Work on a branch, then merge into `main` after the checks of rule 5.
- The remote `upstream` is Niko1221/Strata. The clone is partial (`--filter=blob:none`).
- `git rerere` is on: git records each conflict solution and uses it again when the same conflict comes back in a
  later cherry-pick.
