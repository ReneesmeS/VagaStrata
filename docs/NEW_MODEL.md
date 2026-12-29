# Add a new model

This page tells you how to try a new model on this machine (decision [D-011](DECISIONS.md)).
Follow the steps in order. Use the first path in step 2 that fits the model.

## 1. Check the fit before you download

1. Find the architecture of the model: `general.architecture` in the GGUF metadata, or `config.json`.
2. Look for support: the engine's model families (below), upstream Strata (`vaga/upstream_digest.py`) and llama.cpp.
3. Look in [research/models.md](../research/models.md). If the file is already on the disk, do not download it again.
4. Check the disk. The SSD must keep at least 15% free space after the download (decision [D-012](DECISIONS.md)).
5. Estimate the memory:
   - VRAM is 8 GB. The weights that each token uses, the KV cache at your context and about 1 GB of work buffers
     must fit there, or the engine streams them.
   - RAM is 32 GB. Keep about 5 GiB free for Windows. A MoE model can keep its experts in RAM.
   - A dense model that does not fit in VRAM runs much slower, because each token must read every weight.

## 2. Choose the path

| The model is ... | Path | Work |
|---|---|---|
| A new size of the Qwen4 family (`qwen4exp`) | Make a shape header, build that shape, make the pack (see below) | Hours |
| A family that upstream Strata runs: Qwen3.6 (also Ornith-1.5), Ling 3.2, Inkling 2 (a looped MoE) or Hy4-Flash | Restore its engine from git (see below) | Hours to one day |
| A family that upstream adds later | Take its folders from the upstream release (`git checkout <tag> -- <folders>`), add its CMake lines, build and measure. We do not merge releases (decision D-018). | Hours to one day |
| A looped variant of Qwen4 | The `q4_lite` build has the Loop adapter (`--loop-adapter`, `--loop-passes`). Get the adapter file and test it as an experiment. | Hours |
| A dense model, or an architecture that Strata does not run | Run it with llama.cpp first, with the same prompts. Port it into the engine only if a measured gap justifies the work. | Minutes with llama.cpp; weeks for a port |

### A new shape of the Qwen4 family

1. Make the shape header from the GGUF:

   ```bat
   .venv\Scripts\python.exe terminal\tools\q4geo_synth.py --from-gguf <shard 1> --header engine\include\strata\core\geometries\<name>.hpp
   ```

2. Build the shape: `vaga\build.cmd <name>`.
3. Make the pack, the draft layer and the expert profile as in [RUN.md](RUN.md). Give `--n-layer` and `--n-expert`
   of the new model to `make_profile.py`.

### Restore a family that Phase A removed

Phase A4 removed the engines, and Phase B1 removed their tools and tests. They removed whole files and moved no
other file, so the files come back from upstream v0.2.27, our base, which has each family complete. Step B2 also took
the code for `inkling`, `hy4` and `ling32` out of the shared files of the server (decision D-027).

1. Get upstream v0.2.27 one time (only the commit and its folders; git reads the files when they are needed):

   ```bat
   git remote add upstream https://github.com/Niko1221/Strata.git
   git fetch --filter=blob:none upstream tag v0.2.27
   ```

2. List the files of the family that our tree does not have. Use its name in the path (`qwen35`, `q36`, `ornith`,
   `inkling`, `hy4` or `ling32`):

   ```bat
   git diff --name-only --diff-filter=D v0.2.27 HEAD -- "*ling32*"
   ```

   Some files that a family needs have another name:
   - `hy4`: `terminal/serve/hytk.py`.
   - `ling32`: `terminal/serve/hy4_kind.py`, `terminal/tools/hy4_tokenizer.py`, and `hy4_family.py` and `hy4_fit.py` in
     `terminal/strata_control`.

   The list also has the setup files and the tests of the setup. Do not take them: this fork has no installer (decision
   D-028). The Control files of a family (`terminal/strata_control`) import parts of the installer, for example
   `strata_manifest.py`, `engine_component.py` and `models.py`. Do not take these either. Write the few functions that
   the server needs into the file of the family. `terminal/serve/test_server_reach.py` names each import that is
   missing. Add the Control files that you take to its list.

3. Take these files from v0.2.27: `git checkout v0.2.27 -- <paths>`.
4. Add back its CMake lines: `git diff v0.2.27 HEAD -- engine/CMakeLists.txt engine/cmake` shows them.
5. For `inkling`, `hy4` and `ling32`, add back their lines in the shared files of the server: `server.py`,
   `server_parts`, `frontend.py`, `responses.py`, `replicas.py`, `runconfig.py`, `toolformat.py` and `web`.
   `git diff v0.2.27 HEAD -- terminal/serve` shows them. It also shows other changes: take only the lines of the
   family.
6. Compare the family with the newest upstream release. Upstream may have changed it since. A newer upstream version
   can need newer shared engine code than ours (decision D-018), so its port can take more work.
7. Build, run the engine tests of that family, and measure.

## 3. Measure and record

1. Measure the model with [BENCHMARK.md](BENCHMARK.md). Use the same prompts for each engine.
2. Check the quality: compare the first different tokens with llama.cpp, or measure the KL divergence with
   `llama-perplexity`.
3. Write an experiment file in [research/](../research/README.md).
4. Add the model to [research/models.md](../research/models.md).
5. If the model becomes one of the models of this fork (D-011), write a decision in [DECISIONS.md](DECISIONS.md).
