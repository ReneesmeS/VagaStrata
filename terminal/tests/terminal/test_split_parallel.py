"""The run config of the all-cards split engine always carries `--batch N`, its lanes: "parallel" sets this number (at most 8), and --parallel is accepted beside it."""

from __future__ import annotations

import unittest


SPLIT_ARGS = ["--native", "/m/x-00001.gguf", "--mtp", "/m/mtp/rt", "--draft-vocab", "/e/draft_vocab_en.bin", "--max-context", "131072",
              "--spec", "6", "--lookup", "15", "--conversation-cache-mib", "4096", "--batch", "6"]
LAYER_ARGS = ["--pack", "/m/packs/x", "--native", "/m/x-00001.gguf", "--spec", "4", "--mtp", "/m/mtp/rt"]


def split_cfg(lanes: int = 6, **more) -> dict:
    args = list(SPLIT_ARGS)
    args[args.index("--batch") + 1] = str(lanes)
    return {"exe": "/e/strata-split-2-sm120", "args": args, "tokenizer": "/m/tokenizer", "model_name": "m", "port": 8080,
            "split_engine_note": "Using the all-cards split engine on 2 cards.", "drafting": "mtp", **more}


def layer_cfg(**more) -> dict:
    return {"exe": "/e/strata", "args": list(LAYER_ARGS), "tokenizer": "/m/tokenizer", "model_name": "m", "port": 8080, **more}


class LaneClamp(unittest.TestCase):
    """The split engine runs 1..8 lanes ("sfnx: --batch must be 1..8"): a larger number is cut to 8 in the server's --batch."""

    def test_a_profile_parallel_of_16_gives_the_servers_batch_8(self):
        from serve.server import parallel_args
        for n, want in ((16, "8"), (32, "8"), (3, "3"), (8, "8")):
            args = list(SPLIT_ARGS)
            parallel_args(split_cfg(parallel=n), args)
            self.assertEqual(args[args.index("--batch") + 1], want, n)


class ParallelFlag(unittest.TestCase):
    def test_the_servers_parallel_flag_is_accepted_for_the_split_and_still_refused_beside_another_batch(self):
        """--parallel N next to --batch in the saved arguments is refused, but not for the split engine's run config."""
        from serve.server import parallel_flag_conflicts
        self.assertFalse(parallel_flag_conflicts(split_cfg()))
        self.assertFalse(parallel_flag_conflicts(layer_cfg()))
        self.assertTrue(parallel_flag_conflicts(layer_cfg(args=LAYER_ARGS + ["--batch", "6"])))
        self.assertTrue(parallel_flag_conflicts(layer_cfg(args=LAYER_ARGS + ["--slots", "6"])))


if __name__ == "__main__":
    unittest.main()
