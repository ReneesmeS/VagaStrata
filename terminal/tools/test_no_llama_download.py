"""OWN-1B: nothing downloads llama.cpp to build, package or install Strata.

ggml (third_party/strata-ggml) and gguf-py (third_party/strata-gguf-py) are vendored at the llama.cpp pin; strata-vision is Strata's own reader since
0.2.16 (third_party/strata-llama only feeds its test oracles). This test reads the release scripts, Docker files, CI workflows and setup.py and fails when one of them fetches llama.cpp again or requires a checkout.
The two-release overrides (STRATA_GGML_DIR, LLAMA, GG, --llama, STRATA_GGUF_PY) are gone; the only way to point a build at a llama.cpp checkout is the test oracle option -DSTRATA_ORACLE_GGML_DIR (tests only).

    python -m unittest tools.test_no_llama_download -v
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCRIPTS = ["tools/packaging/build_cuda_linux.sh", "tools/packaging/build_cuda_linux_aarch64.sh", "tools/packaging/build_cuda_windows.py", "tools/packaging/build_hip_linux.sh", "tools/packaging/build_hip_gfx1103.sh",
           "tools/packaging/build_sycl_linux.sh", "tools/packaging/build_split_cuda.sh", "tools/packaging/build_split_hip.sh",
           "tools/packaging/build_vision_windows.bat", "tools/packaging/build_vision_mac.sh",
           "tools/packaging/mac/build_engine.sh", "engine/spark/build_engine.sh",
           "terminal/tools/hip/build_windows.bat", "tools/docker/Dockerfile.src", "tools/docker/Dockerfile", "tools/docker/entrypoint.sh", ".github/workflows/backends.yml",
           ".github/workflows/metal-build.yml", "engine/metal/setup_mac.py", "engine/sycl/setup_intel.py"]
# a download of llama.cpp: its git remote or archive URL, setup's fetch function, the downloaded folder as a requirement
FETCH = [r"ggml-org/llama\.cpp(\.git|/archive)", r"get_llama_cpp\s*\(", r"LLAMA_CPP_ZIP", r"FETCHCONTENT_SOURCE_DIR_STRATA_LLAMACPP"]
REQUIRED = [r"third_party[/\\]llama\.cpp", r":\?[^}]*llama\.cpp", r"set STRATA_GGML_DIR to"]


if __name__ == "__main__":
    unittest.main()
