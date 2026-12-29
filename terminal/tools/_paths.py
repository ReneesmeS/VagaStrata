"""tools/_paths.py - the GGUF library of the preparation tools: Strata's own reader, writer and quantizers (tools/strata_gguf.py, tools/strata_quants.py)."""
from __future__ import annotations

import sys
from pathlib import Path


def gguf_lib():
    """tools/strata_gguf.py. It has the names of llama.cpp's gguf-py: GGMLQuantizationType, GGUFReader, GGUFWriter, GGUFValueType, quants."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import strata_gguf
    return strata_gguf
