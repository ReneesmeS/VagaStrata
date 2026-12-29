"""What the server checks in the run config before it starts the engine: the programs are named by their paths ("exe", "vision.exe"), the model is one that it
runs, and keys that have no effect are said. A name of upstream's installer ("component:...") is refused at once, with the way out.

    python -m unittest serve.test_engine_path
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EnginePath(unittest.TestCase):
    def start(self, config):
        """The server with this run config. Each config here ends the start before an engine would run."""
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "run.json"
            cfg.write_text(json.dumps(config), encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "serve.server", "--engine", "strata", "--config", str(cfg), "--port", "0"], cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60)

    def test_a_name_of_the_installer_is_refused_with_the_way_out(self):
        for name, config in (("exe", {"exe": "component:strata-engine", "args": []}),
                             ("vision.exe", {"exe": "/x/vagastrata", "args": [], "vision": {"exe": "component:strata-vision"}}),
                             ("vision.cpu_exe", {"exe": "/x/vagastrata", "args": [], "vision": {"exe": "/x/reader", "cpu_exe": "component:strata-vision"}})):
            done = self.start(config)
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertIn(f'"{name}" in the run config', done.stderr)
            self.assertIn("write the path of the program there", done.stderr)

    def test_a_model_that_upstream_retired_is_named(self):
        done = self.start({"exe": "/x/vagastrata", "args": [], "arch": "deepseek41"})
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("this config runs a DeepSeek model (arch deepseek41)", done.stdout)

    def test_a_key_without_an_effect_is_said(self):
        done = self.start({"exe": "/x/vagastrata", "args": [], "dflash2": {"pack": "/m/d.pack"}, "tokenizer": "/no/such/folder"})
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn('not used from the run config: "dflash2". The drafter is the one in "args"', done.stdout)
        self.assertIn("tokenizer is missing", done.stderr, "the start went on to the next check")


if __name__ == "__main__":
    unittest.main()
