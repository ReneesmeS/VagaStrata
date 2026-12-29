"""A model whose n-gram table is in shard 1 gets `--ple-gguf` with that shard on a Mac (strata_control/mac_fit.py engine_args)."""

from __future__ import annotations

import unittest
from pathlib import Path

from strata_control import mac_fit


class SwiftPleShardPaths(unittest.TestCase):
    def test_mac_fit_engine_args_uses_shard_1_for_swift(self):
        shards = [Path("/m/Swift-IQ3_XXS-00001-of-00002.gguf"), Path("/m/Swift-IQ3_XXS-00002-of-00002.gguf")]
        swift_args = mac_fit.engine_args(Path("/p"), shards, Path("/rt"), 32768, family="swift")
        qwen_args = mac_fit.engine_args(Path("/p"), shards, Path("/rt"), 32768, family="qwen")
        self.assertEqual(swift_args[swift_args.index("--ple-gguf") + 1], str(shards[0]))
        self.assertEqual(qwen_args[qwen_args.index("--ple-gguf") + 1], str(shards[1]))


if __name__ == "__main__":
    unittest.main()
