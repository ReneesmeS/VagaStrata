# Build

This page tells you how to build the engine on Windows for an RTX 50 GPU.

## Requirements

- Windows 10 or 11, x64.
- Visual Studio 2022 Build Tools with the C++ tools (`Microsoft.VisualStudio.Component.VC.Tools.x86.x64`).
  CUDA 13.0 to 13.2 accept only Visual Studio 2022.
- The CUDA toolkit 13.0.x. You need only these parts (about 740 MB from the NVIDIA redistributable archives):
  `cuda_nvcc`, `libnvvm`, `cuda_crt`, `cuda_cudart`, `cuda_cccl`, `libcublas`, `cuda_profiler_api`, `cuda_nvtx`.
  The full installer and a driver change are not necessary.
- Python 3.12 for the tools and the server (see [RUN.md](RUN.md)).

> **Caution:** Do not use CUDA 13.2.0 or 13.2.1. Upstream reports that they make wrong code for sm_120.

## Steps

1. Write the CUDA folder into `vaga/local.cmd`. Git ignores this file.

   ```bat
   set "VAGA_CUDA=C:\path\to\cuda-13.0"
   ```

2. Run the build script from the repository folder.

   ```bat
   vaga\build.cmd
   ```

3. Find the engine at `build\vaga-q4_lite\vagastrata.exe`.

The build folder also contains `strata.pdb`, the debug symbols that change a crash dump into source lines.
The program contains only the file name of this PDB. Do not give the PDB to other persons: it contains the full
source paths of the build machine.

The script builds one shape for one GPU type: `vaga\build.cmd [shape] [cuda_arch]`.
The picture reader is a separate program: `vaga\build_vision.cmd` builds `build\vaga-vision\bin\vagastrata-vision.exe`
in about 30 seconds (see [RUN.md](RUN.md), section 7).
The defaults are the shape `q4_lite` (Qwen4-35B-A3B) and `120-real` (RTX 50 cards).
Only the name `q4_lite` compiles the Qwen4 speed changes (`STRATA_Q4_OPT`).

## Settings

| Variable | Meaning | Default |
|---|---|---|
| `VAGA_CUDA` | The CUDA toolkit folder. It must contain `bin\nvcc.exe`. | `CUDA_PATH` |
| `VAGA_JOBS` | The number of compile jobs. Each `nvcc` job can use 1 to 2 GB of RAM. | 8 |

## Time and disk

Measured on an Intel Core Ultra 7 251HX with 32 GB of RAM:

- A full build takes about 5 minutes. The build folder is about 440 MB.
- A change to one source file rebuilds in about 30 seconds.

## Tests

- Python tools and server: `.venv\Scripts\python.exe tools\check --only py-serve` (also `py-tools`, `py-tests`).
  Install the test packages first: `uv pip install --python .venv\Scripts\python.exe -r terminal\requirements-dev.txt`.
- CPU tests of the engine: `vaga\test_cpu.cmd [name pattern]`. The script builds the CPU parts and their tests in
  `build\vaga-tests` (about 640 MB) and runs them: 197 tests in about 3 minutes. They need no GPU and no download; two
  tests need a model pack and are skipped without it. They compare the CPU kernels with ggml bit for bit; the reference
  is `engine/third_party/strata-ggml`. The engine program contains no ggml.
- GPU tests: configure the engine with `-DSTRATA_BUILD_TESTS=ON`, build, then run `ctest` in the build folder. We do not
  run them regularly.
