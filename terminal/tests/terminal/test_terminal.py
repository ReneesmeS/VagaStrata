"""What the server reads from the engine for its telemetry (sample lines, the stage lines of the log), and two checks at the start. No model and no GPU."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from serve.server import (configure_batch_telemetry_env, parse_batch_window_sample,
                          parse_stage_in_flight_sample, parse_engine_stage_line,
                          read_engine_stage_log, visible_device_order)


class ContractTests(unittest.TestCase):
    def test_batch_telemetry_opt_in_and_explicit_disable_are_reversible(self):
        env = {"STRATA_BATCH_TELEMETRY": "1"}
        configure_batch_telemetry_env(env, {}, None)
        self.assertEqual(env["STRATA_BATCH_TELEMETRY"], "1")
        configure_batch_telemetry_env(env, {"batch_telemetry": False}, None)
        self.assertNotIn("STRATA_BATCH_TELEMETRY", env)
        configure_batch_telemetry_env(env, {"batch_telemetry": False}, True)
        self.assertEqual(env["STRATA_BATCH_TELEMETRY"], "1")
        configure_batch_telemetry_env(env, {"batch_telemetry": True}, False)
        self.assertNotIn("STRATA_BATCH_TELEMETRY", env)

    def test_batch_window_sample(self):
        self.assertEqual(parse_batch_window_sample("BSTAT 3 18 9 1000\n"),
                         {"windows": 3, "processed_rows": 18, "active_rows": 9, "elapsed_ms": 1000})
        for invalid in ("BSTAT 0 2 1 100", "BSTAT 1 9 1 100", "BSTAT 1 4 5 100", "BSTAT 2 2 0 100",
                        "BSTAT 1 1 1 0", "BSTAT 1 1 1 extra", "BSTAT " + "9" * 100):
            self.assertIsNone(parse_batch_window_sample(invalid))

    def test_pipeline_stage_sample_is_bounded(self):
        self.assertEqual(parse_stage_in_flight_sample("PSTAT 4 20000 16000 14000 12000 10000\n"),
                         {"elapsed_us": 20000, "in_flight_us": [16000, 14000, 12000, 10000]})
        for invalid in ("PSTAT 1 20000 10000", "PSTAT 4 20000 16000 14000 12000",
                        "PSTAT 4 20000 16000 14000 12000 21000", "PSTAT 2 0 0 0",
                        "PSTAT 2 100 1 -1", "PSTAT 2 100 1 1 extra", "PSTAT " + "9" * 300):
            self.assertIsNone(parse_stage_in_flight_sample(invalid))

    def test_engine_stage_log_is_bounded_and_reports_only_valid_final_ranges(self):
        line = ("strata serve: layer split: layers 0-11 (CUDA0), 12-23 (CUDA1), "
                "24-35 (CUDA2), 36-47 (CUDA3), one hand-off per window")
        self.assertEqual([row["layer_start"] for row in parse_engine_stage_line(line)], [0, 12, 24, 36])
        for bad in (line.replace("12-23", "13-23"), line.replace("CUDA3", "CUDA99"),
                    line.replace("0-11", "0" * 6000 + "-11"),
                    line.replace("one hand-off per window", "unverified")):
            self.assertIsNone(parse_engine_stage_line(bad))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "engine.log"
            path.write_text(line + "\n", encoding="utf-8")
            offset = path.stat().st_size
            self.assertEqual(read_engine_stage_log(str(path), offset), [])
            with path.open("a", encoding="utf-8") as target:
                target.write("INFO engine=0.1.42\n" + line + "\nREADY 4096 stop\n")
            self.assertEqual(len(read_engine_stage_log(str(path), offset)), 4)
            self.assertEqual(read_engine_stage_log(str(path), offset, limit=12), [])
        cuda_env = {"CUDA_VISIBLE_DEVICES": "2,0,3,1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID"}
        self.assertEqual(visible_device_order(cuda_env, "cuda"), [2, 0, 3, 1])
        self.assertEqual(visible_device_order({"CUDA_VISIBLE_DEVICES": "2,0,3,1"}, "cuda"), [])
        self.assertEqual(visible_device_order({"HIP_VISIBLE_DEVICES": "1,0"}, "hip"), [1, 0])
        self.assertEqual(visible_device_order({**cuda_env, "CUDA_VISIBLE_DEVICES": "2,2"}, "cuda"), [])
        self.assertEqual(visible_device_order({**cuda_env, "CUDA_VISIBLE_DEVICES": "9" * 6000}, "cuda"), [])
        self.assertEqual(visible_device_order({"CUDA_VISIBLE_DEVICES": "2,0"}, "sycl"), [])

    def test_offline_server_rejects_remote_image_before_fetch(self):
        from serve.server import ByteTokenizer, ChatTemplate, MockEngine, Service
        tok = ByteTokenizer()
        svc = Service(MockEngine(tok, "ok"), tok,
                      ChatTemplate(Path(__file__).resolve().parents[2] / "serve/chat_template.jinja"))
        svc.offline = True
        messages = [{"role": "user", "content": [{"type": "image", "source": "https://example.com/p.png"}]}]
        with self.assertRaisesRegex(ValueError, "offline mode cannot download"):
            svc.prepare(messages, [], {})

    def test_direct_server_remote_bind_without_key_reaches_engine_load(self):
        # no early exit over the key any more: every way of saying "no key" gets past the key check
        import serve.server as server
        cases = [('{"args":[]}', []), ('{"args":[],"api_key":"none"}', []), ('{"args":[]}', ["--no-api-key"]),
                 ('{"args":[]}', ["--api-key", "none"])]
        for body, extra in cases:
            with tempfile.TemporaryDirectory() as directory:
                profile = Path(directory) / "model.json"
                profile.write_text(body, encoding="utf-8")
                err = io.StringIO()
                with mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(err):
                    with self.assertRaises(SystemExit):
                        server.main(["--engine", "strata", "--config", str(profile),
                                     "--host", "0.0.0.0", "--port", "0", *extra])
                self.assertIn("tokenizer is missing", err.getvalue(), (body, extra))   # past the key check, stopped later


if __name__ == "__main__":
    unittest.main()
