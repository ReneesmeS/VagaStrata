"""#6015: a card that the HIP engine has no code for (an integrated Radeon that is HIP's device 0) is left out at the start (serve/server.py pick_hip_devices)."""

import unittest

from serve.server import parse_hip_devices, pick_hip_devices

MIXED = ("device 0: AMD Radeon(TM) Graphics\n  arch gfx1036, 0.5 GiB, wave32\n  cannot run: this engine is compiled for (gfx1201)\n"
         "device 1: AMD Radeon RX 9070\n  arch gfx1201, 15.9 GiB, wave32\n")


class StartLeavesOutCardsWithoutCode(unittest.TestCase):
    def test_device_0_runs_and_a_card_without_code_behind_it_is_not_shown(self):
        devices = parse_hip_devices("device 0: AMD Radeon RX 9070\n  arch gfx1201, 15.9 GiB, wave32\n"
                                    "device 1: AMD Radeon(TM) Graphics\n  arch gfx1036, 0.5 GiB, wave32\n  cannot run: compiled for (gfx1201)\n")
        self.assertEqual(pick_hip_devices(devices), ([0], None))

    def test_the_mixed_order_runs_on_the_card(self):
        self.assertEqual(pick_hip_devices(parse_hip_devices(MIXED)), ([1], None))

    def test_cards_that_all_run_keep_the_runtime_order(self):
        two = parse_hip_devices("device 0: R9700\n  arch gfx1201, 31.9 GiB, wave32\ndevice 1: R9700\n  arch gfx1201, 31.9 GiB, wave32\n")
        self.assertEqual(pick_hip_devices(two), (None, None))


if __name__ == "__main__":
    unittest.main()
