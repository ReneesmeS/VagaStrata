"""A PC with cards of more than one make: one line says that the other cards exist (strata_control/gpu_fit.py)."""

from __future__ import annotations

import unittest

from strata_control import gpu_fit

NV = {"vendor": "nvidia", "name": "NVIDIA GeForce RTX 5060", "vram_gb": 8.0, "usable": True, "index": 0}
ARC = [{"vendor": "intel", "name": "Intel Arc Pro B65", "vram_gb": 32.0, "usable": True, "index": i} for i in (0, 1)]


class Notes(unittest.TestCase):
    def test_intel_cards_beside_nvidia_are_always_mentioned(self):
        note = gpu_fit.other_vendor_note([NV, *ARC], "nvidia")
        self.assertIn("2 Intel Arc cards (64 GB together)", note)
        self.assertIn("--backend intel", note)

    def test_one_intel_card_and_the_reverse_note(self):
        self.assertIn("an Intel Arc Pro B65 (32 GB)", gpu_fit.other_vendor_note([NV, ARC[0]], "nvidia"))
        back = gpu_fit.other_vendor_note([NV, *ARC], "intel")
        self.assertIn("NVIDIA", back)
        self.assertIn("--backend auto", back)

    def test_no_note_without_other_makes(self):
        self.assertIsNone(gpu_fit.other_vendor_note(ARC, "intel"))


if __name__ == "__main__":
    unittest.main()
