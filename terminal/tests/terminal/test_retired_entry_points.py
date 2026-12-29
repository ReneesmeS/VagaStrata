"""A run config of a model that upstream retired (DeepSeek; strata_control/retired.py) stops the server in plain words before the engine starts."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path


class Server(unittest.TestCase):
    """serve/server.py started directly (a script, Docker, a gateway) with a DeepSeek config: stops before the engine starts."""

    def run_server(self, cfg: dict) -> tuple[int, str]:
        from serve import server
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text(json.dumps(cfg), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = server.main(["--config", str(p), "--port", "0"])
            return code, out.getvalue()

    def test_arch(self):
        code, out = self.run_server({"exe": "/nowhere/strata-dsv41", "args": [], "arch": "deepseek41"})
        self.assertEqual(code, 2)
        self.assertIn("this config runs a DeepSeek model (arch deepseek41)", out)
        self.assertIn("so the server stops here. The model files were not changed.", out)

    def test_tokenizer_without_arch(self):
        with tempfile.TemporaryDirectory() as d:
            tok = Path(d) / "tok"
            tok.mkdir()
            (tok / "tokenizer.json").write_text(json.dumps({"pre": "deepseek3"}), encoding="utf-8")
            code, out = self.run_server({"exe": "/nowhere/strata", "args": [], "tokenizer": str(tok)})
        self.assertEqual(code, 2)
        self.assertIn("(DeepSeek tokenizer)", out)


if __name__ == "__main__":
    unittest.main()
