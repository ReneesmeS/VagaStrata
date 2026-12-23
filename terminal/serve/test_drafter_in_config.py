"""A Qwen4 run config that names the DFlash2 drafter and its file starts as it is written (strata_control/drafting.py apply).

    python -m unittest serve.test_drafter_in_config
"""
import unittest

from strata_control import drafting

ARGS = ["--native", "/m/x.gguf", "--draft", "dflash2", "--draft-model", "/m/d.pack", "--draft-tap", "block-input", "--spec", "8", "--draft-conf", "0.5"]


class DrafterInConfig(unittest.TestCase):
    def test_its_options_stay_as_they_are(self):
        for choice in ({}, {"drafting": "auto"}, {"drafting": "dflash2"}):
            cfg = {"args": list(ARGS), "model_name": "Qwen4-35B-A3B", **choice}
            self.assertEqual(drafting.apply(cfg).drafter, "dflash2", choice)
            self.assertEqual(cfg["args"], ARGS, choice)

    def test_the_off_switch_still_works(self):
        cfg = {"args": list(ARGS), "model_name": "Qwen4-35B-A3B", "drafting": "off"}
        self.assertEqual(drafting.apply(cfg).drafter, "off")
        self.assertNotIn("--draft-model", cfg["args"])


if __name__ == "__main__":
    unittest.main()
