"""More than 8 requests at once on a layer split: the pipelined groups hold up to 8 slots each, so the server does not say that the number is cut."""

from __future__ import annotations

import unittest


class ServerMessage(unittest.TestCase):
    def test_more_than_eight_slots_on_a_layer_split_is_not_cut_in_the_message(self):
        import contextlib
        import io
        from serve import server as S
        split = {"parallel": 32, "gpu": [0, 1, 2, 3], "layer_split": "13,26,39", "args": ["--pack", "/p"]}
        one = {"parallel": 32, "gpu": 0, "args": ["--pack", "/p"]}
        for cfg, said in ((split, False), (one, True)):
            with self.subTest(gpus=len(S.gpu_list(cfg))):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(S.parallel_args(cfg, cfg["args"]), ["--batch", "32"])
                self.assertEqual("runs at most" in out.getvalue(), said)

if __name__ == "__main__":
    unittest.main()
