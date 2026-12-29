"""Regression tests for Pass 2 serve fixes:
- #6686: /v1/models and /v1/models/<id> include OpenAI-required `created` (int) and `owned_by` ("strata")
- the thinking selector of the page: Off, Low, Medium, High
- #6621: family base alias matching in Service.check_model
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1]
if str(TERMINAL) not in sys.path:
    sys.path.insert(0, str(TERMINAL))

from serve.frontend import ChatTemplate  # noqa: E402
from serve.server import (  # noqa: E402
    ByteTokenizer,
    MockEngine,
    Service,
    serve,
)

WEB = Path(__file__).resolve().parent / "web"


class TestModelsOpenAISchema6686(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tok = ByteTokenizer()
        cls.svc = Service(
            MockEngine(tok, "</think>\n\nok", max_context=8192),
            tok,
            ChatTemplate(TERMINAL / "serve" / "chat_template.jinja"),
            model_name="qwen3.8-flash-next-iq3_xxs",
        )
        cls.svc.set_aliases(["qwen"])
        cls.httpd = serve(cls.svc, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path: str) -> dict:
        with urllib.request.urlopen(self.base + path, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_models_list_and_retrieve_include_created_and_owned_by(self):
        for path in ("/v1/models", "/models"):
            body = self._get(path)
            self.assertEqual(body["object"], "list")
            self.assertEqual(len(body["data"]), 2)
            for item in body["data"]:
                self.assertIsInstance(item["created"], int)
                self.assertGreater(item["created"], 1_700_000_000)
                self.assertEqual(item["owned_by"], "strata")
                self.assertEqual(item["object"], "model")
                self.assertEqual(item["status"]["value"], "loaded")
                self.assertEqual(item["max_model_len"], 8192)
                self.assertIn("architecture", item)

        for path in ("/v1/models/qwen3.8-flash-next-iq3_xxs", "/v1/models/qwen", "/models/qwen"):
            item = self._get(path)
            self.assertIsInstance(item["created"], int)
            self.assertEqual(item["owned_by"], "strata")


class TestCheckModelFamilyAlias(unittest.TestCase):
    def _svc(self, model_name: str):
        tok = ByteTokenizer()
        return Service(MockEngine(tok, "ok", max_context=4096), tok, ChatTemplate(TERMINAL / "serve" / "chat_template.jinja"), model_name=model_name)

    def test_family_base_alias_accepted_while_cross_family_and_wrong_quant_rejected(self):
        svc = self._svc("qwen3.8-flash-next-iq3_s")
        for name in ("qwen3.8-flash-next-iq3_s", "qwen3.8-flash-next", "iq3_s", "claude-sonnet-4-5-20250929"):
            self.assertIsNone(svc.check_model({"model": name}), name)
        for name in ("qwen3.8-flash-next-iq2_xs", "iq2_xs", "inkling-2-mini-sq-20", "hy4-flash", "ling-3.2-air"):
            self.assertIsNotNone(svc.check_model({"model": name}), name)
        svc.strict_model = True                                 # strict_model rejects family base aliases too
        self.assertIsNotNone(svc.check_model({"model": "qwen3.8-flash-next"}))
        self.assertIsNone(svc.check_model({"model": "qwen3.8-flash-next-iq3_s"}))

    def test_a_model_name_of_our_own(self):
        svc = self._svc("qwen4-35b-a3b-mine")
        for name in ("qwen4-35b-a3b-mine", "qwen4-35b-a3b", "gpt-4"):
            self.assertIsNone(svc.check_model({"model": name}), name)
        self.assertIsNotNone(svc.check_model({"model": "inkling-2-mini"}))


class ThinkingLevels(unittest.TestCase):
    def test_health_names_the_family(self):
        tok = ByteTokenizer()
        svc = Service(MockEngine(tok, "ok", max_context=4096), tok, ChatTemplate(TERMINAL / "serve" / "chat_template.jinja"), model_name="qwen4-35b-a3b")
        svc.set_family("qwen4")
        self.addCleanup(lambda: svc.set_family(None))
        httpd = serve(svc, port=0)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        with urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}/health", timeout=15) as r:
            self.assertEqual(json.loads(r.read().decode("utf-8"))["family"], "qwen4")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_selector_of_the_page(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        seg = html[html.index('id="s-thinking"'):]
        self.assertEqual(re.findall(r'data-v="([a-z]+)"', seg[:seg.index("</div>")]), ["none", "low", "medium", "high"])

        src = (WEB / "app.js").read_text(encoding="utf-8")
        level_js = next(line for line in src.splitlines() if line.startswith("function thinkingLevel("))
        shared_start = src.index("function sharedDefaults")
        shared_js = src[shared_start:src.index("async function saveShared", shared_start)]
        script = ("function samplingUntouched() { return true; }\nfunction projectionLoaded() { return false; }\n" + level_js + "\n" + shared_js + "\n"
                  "console.log(JSON.stringify({levels: ['none','low','medium','high','max',undefined].map(thinkingLevel), shared: ['none','high','max'].map(v => sharedDefaults({thinking:v, temperature:1}))}));\n")
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        got = json.loads(res.stdout)
        self.assertEqual(got["levels"], ["none", "low", "medium", "high", "high", "high"])
        self.assertEqual(got["shared"], [{"reasoning_effort": v} for v in ("none", "high", "high")])


if __name__ == "__main__":
    unittest.main()
