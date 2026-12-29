"""The words for the cards of a run, and the numbers and the order of the cards from CUDA_VISIBLE_DEVICES (strata_control/gpu_roles.py)."""

from __future__ import annotations

import unittest

from strata_control import gpu_roles


class CardNumbers(unittest.TestCase):
    def test_describe_keeps_the_screens_count_and_the_plan_adds_the_gpu_flag_number(self):
        cs = [{"index": 0, "name": "RTX 3060", "vram_gb": 12}, {"index": 1, "name": "RTX 4070 Ti", "vram_gb": 12}]
        self.assertEqual(gpu_roles.describe({0: "helper", 1: "main"}, cs), "Main: GPU 2 RTX 4070 Ti. Helper: GPU 1 RTX 3060.")
        self.assertEqual(gpu_roles.describe({0: "helper", 1: "main"}, cs, card_numbers=True), "Main: GPU 2 (--gpu 1) RTX 4070 Ti. Helper: GPU 1 (--gpu 0) RTX 3060.")


class EnvVisible(unittest.TestCase):
    def test_numbers_and_order(self):
        ev = lambda v, env, **kw: gpu_roles.env_visible([0, 1, 2, 3], v, env, **kw)             # noqa: E731
        self.assertIsNone(ev("nvidia", {}))
        self.assertEqual(ev("nvidia", {"CUDA_VISIBLE_DEVICES": "1,0"}, alike=True), [1, 0])
        self.assertEqual(ev("nvidia", {"CUDA_VISIBLE_DEVICES": ""}), [])
        self.assertEqual(ev("nvidia", {"CUDA_VISIBLE_DEVICES": "0,9,1"}, alike=True), [0], "an entry that is no card ends the list, as CUDA reads it")

    def test_a_uuid_or_an_ambiguous_order_is_not_guessed(self):
        self.assertIsNone(gpu_roles.env_visible([0, 1], "nvidia", {"CUDA_VISIBLE_DEVICES": "GPU-1234"}, alike=True))
        self.assertIsNone(gpu_roles.env_visible([0, 1], "nvidia", {"CUDA_VISIBLE_DEVICES": "1"}), "different cards, CUDA's own order: not the nvidia-smi numbers")
        self.assertEqual(gpu_roles.env_visible([0, 1], "nvidia", {"CUDA_VISIBLE_DEVICES": "1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID"}), [1])
        self.assertIsNone(gpu_roles.env_visible([0, 1], "amd", {"ROCR_VISIBLE_DEVICES": "GPU-1234"}))
        self.assertIsNone(gpu_roles.env_visible([0, 1], "intel", {"CUDA_VISIBLE_DEVICES": "0"}))


if __name__ == "__main__":
    unittest.main()
