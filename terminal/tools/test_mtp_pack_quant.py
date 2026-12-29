"""tools/mtp_pack.py q8_0 and q2_0: the quantizers with which tools/mtp_rt_q4.py makes the draft layer's files (docs/RUN.md). A block has the size and the scale
of its format, and the values that it gives back are as near as the format allows.

    python -m unittest tools.test_mtp_pack_quant
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mtp_pack as P  # noqa: E402


class Quantizers(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(3)
        # (not smaller: the fp16 scale of a block of tiny values has few bits, in ggml too)
        self.x = (rng.standard_normal((40, 64)) * 10.0 ** rng.integers(-1, 3, size=(40, 1))).astype(np.float32)
        self.x[0] = 0
        self.x[1] = -1.5

    def test_q8_0(self):
        blob = P.q8_0(self.x)
        self.assertEqual(blob.size, self.x.size // 32 * 34)
        back = P.dequant("q8_0", blob, self.x.size).reshape(-1, 32)
        step = np.abs(self.x.reshape(-1, 32)).max(axis=1, keepdims=True) / 127
        self.assertTrue((np.abs(back - self.x.reshape(-1, 32)) <= step * 0.6).all(), "half a step, and the rounding of the scale")

    def test_q2_0(self):
        blob = P.q2_0(self.x)
        self.assertEqual(blob.size, self.x.size // 64 * 18)
        back = P.dequant("q2_0", blob, self.x.size).reshape(-1, 64)
        scale = blob.reshape(-1, 18)[:, :2].copy().view(np.float16).astype(np.float32)
        levels = np.where(scale > 0, back / np.where(scale > 0, scale, 1), 0)
        self.assertTrue(np.isin(np.rint(levels), (-1, 0, 1, 2)).all() and np.allclose(levels, np.rint(levels)))
        peak = np.abs(self.x).max(axis=1, keepdims=True)                        # the scale of the ggml reference
        reference = np.clip(np.rint(self.x / np.where(peak > 0, peak, 1)), -1, 2) * peak
        error = lambda y: ((y - self.x) ** 2).sum(axis=1)
        self.assertTrue((error(back) <= error(reference) * 1.001 + 1e-12).all(), "not worse than the reference")


if __name__ == "__main__":
    unittest.main()
