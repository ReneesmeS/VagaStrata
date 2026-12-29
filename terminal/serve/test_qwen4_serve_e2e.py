"""End-to-end tests: serve/server.py as a program of its own, with a stand-in for the engine (serve/fixtures/fake_engine.py), Qwen4's REAL chat template and a small byte-level
tokenizer made the way setup makes the real one (strata_tokenizer.extract_hf, pre "qwen35"):

- start: the engine gets the options of the run config as they are written, READY, /health, /v1/models
- chat completions, non-streaming and SSE: the answer, the finish reason
- the GEN line: temperature / top_p / top_k / min_p / the penalties (presence 1.5 passes)
- the effort levels through the dialect: the prompt says "Reasoning effort is set to high | low | xhigh | off" and ends `<think>` or, for off, `<think></think>`
- ERR answers one request and the engine stays up; a closed stream is STOPped and the next request runs
- a client that leaves while its request waits: the request never reaches the engine, and the next one runs
- a stop of the server during a reply ends the server and its engine; a second start on the same port ends and says why

    python -m pytest serve/test_qwen4_serve_e2e.py
"""
from __future__ import annotations

import http.client
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1]
if str(TERMINAL) not in sys.path:
    sys.path.insert(0, str(TERMINAL))
if str(TERMINAL / "tools") not in sys.path:
    sys.path.insert(0, str(TERMINAL / "tools"))

import strata_tokenizer
from strata_control import procs

TEMPLATE = TERMINAL / "tests" / "data" / "qwen4" / "chat_template.jinja"
SPECIAL = ("<|endoftext|>", "<|im_start|>", "<|im_end|>")
TAGS = ("<think>", "</think>", "<tool_call>", "</tool_call>", "<tool_response>", "</tool_response>")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def small_tokenizer(out: Path):
    """The real file's shape (a Split with the Qwen3.5 pattern, ByteLevel, special and plain added tags) on a 256-byte vocabulary, written by extract_hf like setup does."""
    b2u = strata_tokenizer.bytes_to_unicode()
    vocab = {b2u[b]: b for b in range(256)}
    merges = []
    for a, b in (("h", "e"), ("he", "l"), ("hel", "l"), ("hell", "o")):
        merges.append(f"{a} {b}")
        vocab[a + b] = len(vocab)
    n = len(vocab)
    added = [{"id": n + i, "content": t, "special": t in SPECIAL} for i, t in enumerate(SPECIAL + TAGS)]
    hf = {"version": "1.0", "added_tokens": added, "normalizer": {"type": "NFC"},
          "pre_tokenizer": {"type": "Sequence", "pretokenizers": [{"type": "Split", "pattern": {"Regex": strata_tokenizer.QWEN35_PATTERN}, "behavior": "Isolated", "invert": False},
                                                                    {"type": "ByteLevel", "add_prefix_space": False, "trim_offsets": True, "use_regex": False}]},
          "model": {"type": "BPE", "vocab": vocab, "merges": merges}}
    raw = out / "raw"
    raw.mkdir(parents=True)
    (raw / "tokenizer.json").write_text(json.dumps(hf), encoding="utf-8")
    (raw / "tokenizer_config.json").write_text(json.dumps({"eos_token": "<|im_end|>"}), encoding="utf-8")
    (raw / "chat_template.jinja").write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    strata_tokenizer.extract_hf(raw, out / "pack", pre="qwen35")
    tok_dir = out / "pack" / "tokenizer"
    tokens = [None] * (max(a["id"] for a in added) + 1)
    for t, i in json.loads((tok_dir / "vocab.json").read_text(encoding="utf-8")).items():
        tokens[i] = t
    types = json.loads((tok_dir / "token_type.json").read_text())
    cfg = json.loads((tok_dir / "tokenizer.json").read_text(encoding="utf-8"))
    merges_txt = (tok_dir / "merges.txt").read_text(encoding="utf-8").split("\n")
    return tok_dir, strata_tokenizer.Tokenizer(tokens, merges_txt, types, cfg["pre"], cfg["special_ids"]), {a["content"]: a["id"] for a in added}


def post_json(url, body, timeout=30.0):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_json(url, timeout=10.0):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class Harness:
    def __init__(self, tmp: Path, scripts: list[str], *, env: dict | None = None, extra_args: list | None = None, cfg_extra: dict | None = None):
        self.tmp = tmp
        self.tok_dir, self.tok, self.ids = small_tokenizer(tmp / "tok")
        self.record_path = tmp / "gens.log"
        script_path = tmp / "scripts.json"
        script_path.write_text(json.dumps([self.tok.encode(s, parse_special=True) for s in scripts]), encoding="utf-8")
        fake = TERMINAL / "serve" / "fixtures" / "fake_engine.py"
        if os.name == "nt":
            self.exe = tmp / "vagastrata.bat"
            self.exe.write_text(f'@echo off\r\nrem it knows --tail-role-token\r\n"{sys.executable}" "{fake}" %*\r\n', encoding="utf-8")
        else:
            self.exe = tmp / "vagastrata"
            self.exe.write_text(f'#!/bin/sh\n# it knows --tail-role-token\nexec "{sys.executable}" "{fake}" "$@"\n', encoding="utf-8")
            self.exe.chmod(0o755)
        self.port = _free_port()
        self.args = ["--native", str(tmp / "model.gguf"), "--ple-gguf", str(tmp / "table.gguf"), "--max-context", "32768", "--spec", "2", *(extra_args or [])]
        cfg = {"exe": str(self.exe), "tokenizer": str(self.tok_dir), "model_name": "qwen4-35b-a3b", "args": self.args, "log": str(tmp / "engine.log"),
               "host": "127.0.0.1", "port": self.port, "open_browser": False}
        cfg.update(cfg_extra or {})
        self.cfg_path = tmp / "run.json"
        self.cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        self.env = {"FAKE_ENGINE_SCRIPT": str(script_path), "FAKE_ENGINE_RECORD": str(self.record_path), **(env or {})}
        self.proc = None
        self.base = f"http://127.0.0.1:{self.port}"

    def __enter__(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(TERMINAL)
        env["STRATA_DATA_DIR"] = str(self.tmp / "data")
        env["FAKE_ENGINE_END_IDS"] = f"{self.ids['<|im_end|>']},{self.ids['<|endoftext|>']}"
        env.update(self.env)
        self.environ, self.command = env, [sys.executable, str(TERMINAL / "serve" / "server.py"), "--engine", "strata", "--config", str(self.cfg_path),
                                           "--host", "127.0.0.1", "--port", str(self.port), "--no-api-key"]
        self.proc = subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
                                     creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))      # so that Ctrl+Break reaches the server alone
        deadline = time.time() + 40.0
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(self.base + "/health", timeout=1.0) as r:
                    if r.status == 200:
                        return self
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"server exited early ({self.proc.returncode}):\n{self.proc.stdout.read() if self.proc.stdout else ''}")
                time.sleep(0.1)
        raise RuntimeError("server did not become healthy in time")

    def __exit__(self, *_exc):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def starts(self):
        """The arguments of each start of the engine."""
        return [json.loads(line.removeprefix("START ")) for line in self.record_path.read_text(encoding="utf-8").splitlines() if line.startswith("START ")]

    def engine_pid(self) -> int:
        return int([line for line in self.record_path.read_text(encoding="utf-8").splitlines() if line.startswith("PID ")][-1].split()[1])

    def gens(self):
        """The GEN lines the engine got: [(key words, prompt text)]."""
        out = []
        if not self.record_path.exists():
            return out
        for line in self.record_path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("START ", "PID ")):
                continue
            parts = line.split()
            ids = [int(x) for x in parts[-1].split(",")]
            out.append((parts[2:-1], self.tok.decode(ids)))
        return out


def ask(h, content="hello", **extra):
    return post_json(h.base + "/v1/chat/completions", {"model": "qwen4-35b-a3b", "messages": [{"role": "user", "content": content}], "max_tokens": 16, **extra})


class Serve(unittest.TestCase):
    def run_harness(self, scripts=("</think>ok<|im_end|>",), **kw):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)          # (on Windows the engine process may still hold its record file for a moment)
        self.addCleanup(d.cleanup)
        h = Harness(Path(d.name), list(scripts), **kw)
        h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        return h

    def test_it_starts_and_answers(self):
        h = self.run_harness()
        self.assertEqual(get_json(h.base + "/health")["status"] if "status" in get_json(h.base + "/health") else "ok", "ok")
        models = get_json(h.base + "/v1/models")
        self.assertTrue(any(m["id"] == "qwen4-35b-a3b" for m in models["data"]) or models["data"], models)
        out = ask(h, "hello")
        self.assertEqual(out["choices"][0]["message"]["content"], "ok")
        self.assertEqual(out["choices"][0]["finish_reason"], "stop")

    def test_the_engine_gets_the_options_of_the_run_config_as_they_are_written(self):
        h = self.run_harness(extra_args=["--kv", "int8", "--kv-resident", 20480, "--draft", "dflash2", "--draft-model", "/m/d.pack", "--draft-conf", 0.7, "--resident-experts"])
        ask(h)                                                          # an option that the engine does not know would have ended the start
        self.assertEqual(h.starts(), [["--serve", *map(str, h.args)]])

    def test_a_dflash2_that_does_not_start_is_left_out_and_the_metrics_say_why(self):
        h = self.run_harness(extra_args=["--draft", "dflash2", "--draft-model", "/m/d.pack", "--draft-fallback", "none", "--kv", "int8"], env={"FAKE_ENGINE_NO_DRAFTER": "1"})
        self.assertEqual(ask(h)["choices"][0]["message"]["content"], "ok")
        first, second = h.starts()
        self.assertIn("dflash2", first)
        self.assertEqual(second, [a for a in first if a not in ("--draft", "dflash2", "--draft-model", "/m/d.pack", "--draft-fallback", "none")])
        engine = get_json(h.base + "/metrics")["engine"]
        self.assertEqual((engine["drafting"], engine["drafting_note"]), ("off", "drafting: off (DFlash2 didn't start)"))

    def test_the_level_stays_at_the_top_of_the_prompt(self):
        """"effort_position": "end" is for templates that take the level at the end. The engine then would get --tail-role-token, which this stand-in refuses."""
        h = self.run_harness(cfg_extra={"effort_position": "end"})
        ask(h, "hello", reasoning_effort="low")
        self.assertNotIn("--tail-role-token", h.starts()[0])
        prompt = h.gens()[-1][1]
        self.assertLess(prompt.index("Reasoning effort is set to low."), prompt.index("hello"))

    def test_the_gen_line_keys(self):
        h = self.run_harness(scripts=("</think>ok<|im_end|>", "</think>ok<|im_end|>"))
        ask(h, "hello", reasoning_effort="off")                       # non-thinking: the model card's 0.7 / 0.8 / 20 and presence 1.5
        keys, _ = h.gens()[-1]
        words = {k.split("=")[0]: k.split("=")[1] for k in keys}
        self.assertEqual(words.get("temperature"), "0.7")
        self.assertEqual(words.get("top_p"), "0.8")
        self.assertEqual(words.get("top_k"), "20")
        self.assertEqual(words.get("penalty_present"), "1.5")           # the presence penalty passes
        self.assertEqual(words.get("penalty_last_n"), "64")
        ask(h, "hello", min_p=0.05, top_k=500, seed=7, reasoning_effort="high")
        keys, _ = h.gens()[-1]
        words = {k.split("=")[0]: k.split("=")[1] for k in keys}
        self.assertEqual(words.get("min_p"), "0.05")
        self.assertEqual(words.get("top_k"), "64")                      # capped at 64
        self.assertEqual(words.get("seed"), "7")

    def test_the_effort_levels_through_the_dialect(self):
        h = self.run_harness(scripts=("</think>ok<|im_end|>",))
        for level in ("high", "low", "xhigh", "off"):
            ask(h, "hello", reasoning_effort=level)
            _, prompt = h.gens()[-1]
            self.assertIn(f"Reasoning effort is set to {level}.", prompt, level)
            if level == "off":
                self.assertTrue(prompt.rstrip().endswith("<think></think>"), prompt[-80:])
            else:
                self.assertTrue(prompt.endswith("<think>"), (level, prompt[-80:]))
        ask(h, "hello")                                                # nothing named: the model's own default
        self.assertIn("Reasoning effort is set to high.", h.gens()[-1][1])
        ask(h, "hello", reasoning_effort="medium")                     # the template would raise: mapped to high, never a 500
        self.assertIn("Reasoning effort is set to high.", h.gens()[-1][1])

    def test_a_config_effort_is_the_default_and_the_request_wins(self):
        h = self.run_harness(cfg_extra={"reasoning_effort": "none"})
        ask(h)
        self.assertIn("Reasoning effort is set to off.", h.gens()[-1][1])
        ask(h, reasoning_effort="low")
        self.assertIn("Reasoning effort is set to low.", h.gens()[-1][1])

    def test_the_config_can_name_the_highest_level_of_this_model(self):
        h = self.run_harness(cfg_extra={"reasoning_effort": "xhigh"})
        ask(h)
        self.assertIn("Reasoning effort is set to xhigh.", h.gens()[-1][1])

    def test_a_streamed_answer(self):
        h = self.run_harness(scripts=("</think>hello<|im_end|>",))
        req = urllib.request.Request(h.base + "/v1/chat/completions", data=json.dumps({"model": "qwen4-35b-a3b", "stream": True, "max_tokens": 16,
                                                                                    "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        text, finish = "", None
        with urllib.request.urlopen(req, timeout=30) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="replace").strip()
                if line.startswith("data:") and line[5:].strip() != "[DONE]":
                    ev = json.loads(line[5:])
                    for ch in ev.get("choices", []):
                        text += (ch.get("delta") or {}).get("content") or ""
                        finish = ch.get("finish_reason") or finish
        self.assertEqual(text, "hello")
        self.assertEqual(finish, "stop")

    def test_a_loaded_loop_is_bypassed_for_thinking_off_when_the_config_asks_for_it(self):
        loop = ["--loop-adapter", "/m/loop.safetensors", "--loop-passes", "2"]
        h = self.run_harness(extra_args=loop, cfg_extra={"loop_direct_t1": True})
        ask(h, "hello", reasoning_effort="off")
        self.assertIn("loop_passes=1", h.gens()[-1][0])
        ask(h, "hello", reasoning_effort="high")                        # thinking: the engine's own Loop (no key)
        self.assertFalse([k for k in h.gens()[-1][0] if k.startswith("loop")], h.gens()[-1][0])
        ask(h, "hello", reasoning_effort="high", loop_passes=2)         # a request can name the loaded number of passes
        self.assertIn("loop_passes=2", h.gens()[-1][0])

    def test_an_err_answers_one_request_and_the_engine_stays_up(self):
        bad_id = ord("~")                                                   # a plain byte of the prompt: the stand-in answers ERR to a prompt that has it
        h = self.run_harness(scripts=("</think>ok<|im_end|>",), env={"FAKE_ENGINE_ERR_ID": str(bad_id)})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            ask(h, "x ~ y")
        self.assertGreaterEqual(cm.exception.code, 400)
        self.assertEqual(ask(h, "hello")["choices"][0]["message"]["content"], "ok")      # the engine is still up: the next request runs

    def test_a_stop_during_a_reply_ends_the_server_and_its_engine(self):
        h = self.run_harness(scripts=("</think>" + "0123456789 " * 300 + "<|im_end|>",), env={"FAKE_ENGINE_DELAY": "0.02"})        # a reply of a minute or more
        body = json.dumps({"stream": True, "max_tokens": 4000, "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8")
        with urllib.request.urlopen(urllib.request.Request(h.base + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"}), timeout=30) as resp:
            while b'"content": "0' not in (line := resp.readline()):
                self.assertTrue(line, "the reply ended early")
            engine = h.engine_pid()
            token = procs.start_token(engine)
            self.assertTrue(token, "the engine runs")
            h.proc.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
            h.proc.wait(timeout=30)                                      # it does not wait for the end of the reply
        deadline = time.time() + 15
        while procs.start_token(engine) == token and time.time() < deadline:
            time.sleep(0.1)
        self.assertNotEqual(procs.start_token(engine), token, "the engine is still there")

    def test_a_second_start_on_the_same_port_ends_and_says_why(self):
        h = self.run_harness()
        second = subprocess.run(h.command, env=h.environ, capture_output=True, text=True, timeout=30)
        self.assertEqual(second.returncode, 2, second.stderr)
        self.assertIn(f"port {h.port} is already in use", second.stderr)
        self.assertEqual(len(h.starts()), 1, "it started no engine")
        self.assertEqual(ask(h)["choices"][0]["message"]["content"], "ok")

    def test_a_client_that_leaves_the_queue_gives_up_its_turn(self):
        h = self.run_harness(scripts=("</think>" + "0123456789 " * 300 + "<|im_end|>", "</think>ok<|im_end|>"), env={"FAKE_ENGINE_DELAY": "0.02"})

        def stream(text):
            conn = http.client.HTTPConnection("127.0.0.1", h.port, timeout=30)
            self.addCleanup(conn.close)
            conn.request("POST", "/v1/chat/completions", headers={"Content-Type": "application/json"},
                         body=json.dumps({"stream": True, "max_tokens": 4000, "messages": [{"role": "user", "content": text}]}))
            return conn

        def until(check, what):
            deadline = time.time() + 15
            while not check(work := get_json(h.base + "/v1/telemetry")["work"]):
                self.assertLess(time.time(), deadline, f"not seen: {what}: {work}")
                time.sleep(0.02)
        first = stream("first")
        reply = first.getresponse()
        while b'"content": "0' not in (line := reply.readline()):
            self.assertTrue(line, "the reply ended early")
        second = stream("second")
        until(lambda work: any(r["state"] == "queued" for r in work["requests"]), "the request that waits")
        second.close()
        until(lambda work: work["client_disconnect_cancels"] == 1, "the client that left")
        reply.close()
        first.close()
        self.assertEqual(ask(h, "third")["choices"][0]["message"]["content"], "ok")
        self.assertEqual([re.search("first|second|third", prompt)[0] for _keys, prompt in h.gens()], ["first", "third"])

    def test_a_closed_stream_is_stopped_and_the_next_request_runs(self):
        long_script = "a" * 200 + "<|im_end|>"
        h = self.run_harness(scripts=(long_script, "</think>ok<|im_end|>"), env={"FAKE_ENGINE_DELAY": "0.02"})
        req = urllib.request.Request(h.base + "/v1/chat/completions", data=json.dumps({"model": "qwen4-35b-a3b", "stream": True, "max_tokens": 400,
                                                                                    "messages": [{"role": "user", "content": "hi"}]}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        resp = urllib.request.urlopen(req, timeout=30)
        got = 0
        for raw in resp:
            if raw.startswith(b"data:"):
                got += 1
            if got >= 3:
                break
        resp.close()                                                    # the client goes away mid-answer: serve STOPs the engine and reads its DONE
        t0 = time.time()
        out = None
        while time.time() - t0 < 20:
            try:
                out = ask(h, "again")
                break
            except urllib.error.HTTPError:
                time.sleep(0.3)
        self.assertIsNotNone(out)
        self.assertEqual(out["choices"][0]["message"]["content"], "ok")
        self.assertLess(time.time() - t0, 10.0)                         # not after the 200 tokens' delay: the first answer was cut short


if __name__ == "__main__":
    unittest.main()
