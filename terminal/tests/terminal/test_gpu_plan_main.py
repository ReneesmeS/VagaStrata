"""The order of the cards on a layer split: the faster card last, unless it has less VRAM (strata_control/gpu_roles.py speed_stage_order)."""

from __future__ import annotations

import unittest

from strata_control import gpu_roles


class SpeedStageOrder(unittest.TestCase):
    def f(self, *a):
        return gpu_roles.speed_stage_order(*a)

    def test_why(self):
        self.assertEqual(self.f([0, 1], {0: 100.0, 1: 104.9}), ([0, 1], "same", None))                    # within 5%
        self.assertEqual(self.f([0, 1], {0: 100.0, 1: 105.0}), ([0, 1], "kept", None))                    # already faster last
        self.assertEqual(self.f([1, 0], {0: 100.0, 1: 105.0}, {0: 8192, 1: 8192}), ([0, 1], "faster-last", None))
        self.assertEqual(self.f([0, 1], {0: 105.0, 1: 100.0}, {0: 8192, 1: 16384}), ([0, 1], "kept-vram", (8192, 16384)))
        self.assertEqual(self.f([0, 1], {0: 105.0, 1: 100.0}, {0: 16384, 1: 8192}), ([1, 0], "faster-last", None))
        self.assertEqual(self.f([0, 1], {0: 105.0, 1: 100.0}, {0: 8192}), ([1, 0], "faster-last", None))   # a card without a VRAM figure: no guard
        self.assertEqual(self.f([3], {3: 1.0}), ([3], "same", None))

    def test_the_vram_figures_are_asked_only_when_a_reorder_is_on_the_table(self):
        asked = []

        def vram():
            asked.append(1)
            return {0: 8192, 1: 8192}
        self.f([0, 1], {0: 100.0, 1: 101.0}, vram)                  # same speed: no question
        self.f([0, 1], {0: 100.0, 1: 150.0}, vram)                  # already faster last: no question
        self.assertEqual(asked, [])
        self.f([1, 0], {0: 100.0, 1: 150.0}, vram)                  # a reorder: asked once
        self.assertEqual(asked, [1])


if __name__ == "__main__":
    unittest.main()
