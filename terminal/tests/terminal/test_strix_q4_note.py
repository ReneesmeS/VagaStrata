"""0.2.10: UD-Q4_K_XL on a Strix Halo is warned about (warn only). Remove with the stall fix."""

from __future__ import annotations

import unittest

from strata_control import gpu_fit

NV = {"vendor": "nvidia", "name": "NVIDIA GeForce RTX 5060", "vram_gb": 8.0, "usable": True, "index": 0}


class StrixQ4(unittest.TestCase):
    STRIX = {"vendor": "amd", "name": "AMD Radeon 8060S", "arch": "gfx1151", "vram_gb": 96.0}

    def test_warns_for_the_one_model_on_the_one_chip_and_never_otherwise(self):
        note = gpu_fit.strix_q4_stall_note("ud-q4_k_xl", [self.STRIX])
        self.assertIn("older engines", note)
        self.assertNotIn("7 of 30", note)
        self.assertIn("0.1.62", note)
        self.assertIn("UD-IQ4_XS", note)
        self.assertIsNone(gpu_fit.strix_q4_stall_note("UD-IQ4_XS", [self.STRIX]))
        self.assertIsNone(gpu_fit.strix_q4_stall_note("UD-Q4_K_XL", [NV]))
        self.assertIsNone(gpu_fit.strix_q4_stall_note(None, None))


if __name__ == "__main__":
    unittest.main()
