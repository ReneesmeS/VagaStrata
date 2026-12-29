"""serve/test_tool_markup_retry.py - (a): a reply to a request with tools that ends in tool-call markup that is no call (a
name the request did not declare, a call cut before its end, a block that reads as no call) is written again once, inside
the same request; strata_unread_tool_markup marks a reply that still ends in such markup.  The 43 forms are the shapes of a
user's report of agent turns that stopped (499 turns, 63 sessions): its 30 undeclared names and 13 cut or unreadable blocks,
rewritten with neutral text.  Against a scripted engine (no GPU, no pack).

    python -m unittest serve.test_tool_markup_retry -v
"""
from __future__ import annotations

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve.frontend import ChatTemplate, OutputParser  # noqa: E402
from serve.server import (ByteTokenizer, MockEngine, Service, ToolMarkupHold, closest_declared,  # noqa: E402
                          dead_markup_tail, markup_names, serve)

ROOT = Path(__file__).resolve().parents[1]
DECLARED = ["pwsh", "read", "write", "edit", "glob", "grep", "background_jobs", "ask_user_question", "todo_write",
            "web_fetch", "web_search"]
P = {"type": "object", "properties": {"command": {"type": "string"}, "description": {"type": "string"},
                                      "file_path": {"type": "string"}, "content": {"type": "string"}}}
TOOLS = [{"name": n, "parameters": P} for n in DECLARED]


def call(name, **params):
    body = "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in params.items())
    return f"<tool_call>\n<function={name}>\n{body}</function>\n</tool_call>"


# The report's 30 undeclared names (the name the model wrote, the declared one the hint should give, if any)
REJECTED = [("delete", None), ("delete", None), ("delete", None), ("psh", "pwsh"), ("psh:", "pwsh"),
            ("read_file", "read"), ("read_file", "read"), ("pash", "pwsh"), ("exec", None), ("exec", None),
            ("exec", None), ("exec", None), ("exec", None), ("Bash", None), ("PowerShell", None), ("exec", None),
            ("background_job", "background_jobs"), ("background_job", "background_jobs"), ("task", None),
            ("task", None), ("powrsh_placeholder", None), ("write_file", "write"), ("write_file", "write"),
            ("psn", None), ("psh", "pwsh"), ("pash", "pwsh"), ("ask_user_questions", "ask_user_question"),
            ("gread", "read"), ("run", None), ("pwash", "pwsh")]
# The report's cut and unreadable blocks, as shapes (the reason the server gives)
CUT_OR_GARBAGE = [
    ("Let me look at the folder first.\n<tool_call>", "cut_off"),                                    # bare opener
    ("<tool_call>\n<parameter name=\"command\">ls\n</parameter>\n<parameter=description>\nlist the", "cut_off"),
    ("<tool_call>\n<function=pw", "cut_off"),
    ("<tool_call>\n<=>\n</parameter>\n<parameter=command>\nls\n</parameter>\n</function>\n</tool_call>", "unreadable"),
    ("I will run it now.\n<tool_call>\n<=true>\n</invoke>\n</function>\n</tool_call>", "unreadable"),
    ("<tool_call>", "cut_off"),
    ("<tool_call>\n<=>\n</function>\n</tool_call>", "unreadable"),
    ("Next step.\n\n<tool_call>", "cut_off"),
    ("<tool_call>\n", "cut_off"),
    ("<tool_call>\n</function>\n</tool_call>", "unreadable"),
    ("<tool_call>\n<=command>\n</function>\n</tool_call>", "unreadable"),
    ("<tool_call>\n<function=", "cut_off"),
]
PROSE_ONLY = "I will read the file and then edit the line that sets the port."   # the report's 13th: no markup at all


def rejected_text(i, name):
    lead = "Checking the log.\n" if i % 4 == 1 else ""
    return lead + call(name, command="Get-ChildItem .\\logs", description="list the logs")


def run_hold(raw, step=0):
    """-> (events sent, the hold) after the parser and the hold read `raw` and the model stopped, as Service._run does."""
    p = OutputParser(thinking=False, tools=TOOLS, stream_tools=True, recover=True, declared_only=True)
    hold, out = ToolMarkupHold(True), []
    w = step or len(raw) or 1
    for i in range(0, len(raw), w):
        out += hold.push(p.feed(raw[i:i + w]))
    out += hold.push(p.finish("stop"))
    return out, hold


class DeadMarkupTail(unittest.TestCase):
    def test_ends(self):
        for text, want in [("<tool_call>", "cut_off"), ("ok\n<tool_call>\n<function=x>\n", "cut_off"),
                           ("ok\n" + call("x", a=1), "unreadable"), ("ok\n<function=x>\n</function>", "unreadable"),
                           ("ok\n<function=x>\n<parameter=a>", "cut_off"),
                           ("<tool_call>\n</function>\n</tool_call>\n\n", "unreadable")]:
            with self.subTest(text=text):
                got = dead_markup_tail(text)
                self.assertIsNotNone(got)
                self.assertEqual(got[1], want)
                self.assertTrue(text[got[0]:].startswith(("<tool_call>", "<function=")))

    def test_not_an_end(self):
        for text in ["plain answer", call("x", a=1) + "\n\nDone: the file is fixed.",
                     "Write `<tool_call>` to call a tool.", "```\n<tool_call>\n<function=x>\n```",
                     "```xml\n" + call("x", a=1), "see <function=x> in the doc"]:
            with self.subTest(text=text):
                self.assertIsNone(dead_markup_tail(text))

    def test_a_run_of_blocks_starts_at_the_first(self):
        text = "Two tries.\n" + call("a", q=1) + "\n" + call("b", q=2) + "\n"
        start, reason = dead_markup_tail(text)
        self.assertEqual((text[start:start + 11], reason), ("<tool_call>", "unreadable"))
        self.assertEqual(text[:start], "Two tries.\n")


class ReportShapes(unittest.TestCase):
    """The parser and the hold over the report's 43 stops: 42 end in markup the server writes again; prose does not."""

    def test_all_43(self):
        verdicts = []
        for step in (0, 1):
            seen = []
            for i, (name, near) in enumerate(REJECTED):
                raw = rejected_text(i, name)
                out, hold = run_hold(raw, step)
                dead = dead_markup_tail(hold.text) if hold.held and not hold.calls else None
                with self.subTest(case=i, step=step):
                    self.assertIsNotNone(dead, raw)
                    names = [x for x in markup_names(hold.text) if x not in DECLARED]
                    self.assertEqual(names, [name.strip()])
                    self.assertEqual(closest_declared(names[0], DECLARED), near)
                    sent = "".join(e.text for e in out if e.kind == "content")
                    self.assertEqual(sent, raw[:raw.index("<tool_call>")])      # the words before it went out
                seen.append("rejected")
            for raw, reason in CUT_OR_GARBAGE:
                out, hold = run_hold(raw, step)
                dead = dead_markup_tail(hold.text) if hold.held and not hold.calls else None
                with self.subTest(raw=raw, step=step):
                    self.assertIsNotNone(dead)
                    self.assertEqual(dead[1], reason)
                    self.assertFalse(any(e.kind in ("tool_call", "tool_start") for e in out))
                seen.append(reason)
            out, hold = run_hold(PROSE_ONLY, step)
            self.assertFalse(hold.held)
            self.assertEqual("".join(e.text for e in out), PROSE_ONLY)
            verdicts.append(seen)
        self.assertEqual(verdicts[0], verdicts[1])
        self.assertEqual(len(verdicts[0]), 42)

    def test_a_declared_call_is_never_held(self):
        raw = "Reading it.\n" + call("read", file_path="a.txt")
        out, hold = run_hold(raw, 1)
        self.assertTrue(hold.calls)
        self.assertEqual([e.call.name for e in out if e.kind == "tool_call"], ["read"])

    def test_prose_after_the_block_releases_it(self):
        raw = call("exec", command="ls") + "\n\nThat tool does not exist here, so here is the answer: 4."
        out, hold = run_hold(raw, 1)
        self.assertFalse(hold.held)
        self.assertEqual("".join(e.text for e in out if e.kind == "content"), raw)


class Scripted(MockEngine):
    """Each generate() call (a pass, the retry included) gets the next text; the last one repeats."""

    def __init__(self, tok, texts):
        super().__init__(tok, "x", max_context=32768)
        self.texts, self.prompts = list(texts), []

    def generate(self, ids, max_new, sampling, cancel, embeddings=None):
        self.prompts.append(list(ids))
        text = self.texts[min(len(self.prompts) - 1, len(self.texts) - 1)]
        yield from (self.tok.encode(text) + self.tok.encode("<|im_end|>", parse_special=True))[:max_new]


OPENAI_TOOLS = [{"type": "function", "function": {"name": n, "parameters": P}} for n in DECLARED]


class ServerRetry(unittest.TestCase):
    def start(self, texts, env=None):
        self.tok = ByteTokenizer()
        self.engine = Scripted(self.tok, texts)
        with mock.patch.dict(os.environ, env or {}):
            self.svc = Service(self.engine, self.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        self.httpd = serve(self.svc, port=0)
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def post(self, path, body):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return json.loads(raw) if not body.get("stream") else raw

    def chat(self, tools=OPENAI_TOOLS, **extra):
        return self.post("/v1/chat/completions", {"model": "m", "max_tokens": 4000, "tools": tools,
                                                  "messages": [{"role": "user", "content": "list the logs"}], **extra})

    def metric(self, name):
        with urllib.request.urlopen(self.base + "/metrics/prometheus", timeout=30) as r:
            for line in r.read().decode().splitlines():
                if line.startswith(name + " "):
                    return float(line.split()[1])
        return None

    def test_an_undeclared_name_is_written_again_as_a_declared_call(self):
        good = call("pwsh", command="Get-ChildItem .\\logs")
        self.start(["</think>\n\nChecking.\n" + call("exec", command="Get-ChildItem .\\logs"), good])
        b = self.chat()
        msg = b["choices"][0]["message"]
        self.assertEqual(b["choices"][0]["finish_reason"], "tool_calls")
        self.assertEqual([c["function"]["name"] for c in msg["tool_calls"]], ["pwsh"])
        self.assertNotIn("exec", msg.get("content") or "")
        self.assertEqual((msg.get("content") or "").strip(), "Checking.")
        self.assertNotIn("strata_rejected_tool_calls", b)
        self.assertNotIn("strata_unread_tool_markup", b)
        self.assertEqual(len(self.engine.prompts), 2)
        retry = self.tok.decode(self.engine.prompts[1])
        note = retry[len(self.tok.decode(self.engine.prompts[0])):]
        self.assertIn("`exec`, which is not one of the tools you can call", note)
        for n in DECLARED:
            self.assertIn(n, note)
        self.assertTrue(note.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n"))
        self.assertEqual(self.metric("strata:tool_markup_retries_total"), 1)

    def test_the_hint_names_the_closest_declared_tool(self):
        self.start(["</think>\n\n" + call("read_file", file_path="a.txt"), call("read", file_path="a.txt")])
        b = self.chat()
        self.assertEqual([c["function"]["name"] for c in b["choices"][0]["message"]["tool_calls"]], ["read"])
        self.assertIn("Did you mean `read`?", self.tok.decode(self.engine.prompts[1]))

    def test_a_forced_call_is_opened_again(self):
        """tool_choice "required": the retry's reply opens with the call's opening too, as the first one did."""
        self.start([call("exec", command="ls")[len("<tool_call>\n"):], call("pwsh", command="ls")[len("<tool_call>\n"):]])
        b = self.chat(tool_choice="required", chat_template_kwargs={"enable_thinking": False})
        self.assertEqual(b["choices"][0]["finish_reason"], "tool_calls")
        self.assertEqual([c["function"]["name"] for c in b["choices"][0]["message"]["tool_calls"]], ["pwsh"])
        self.assertTrue(self.tok.decode(self.engine.prompts[1]).endswith("</think>\n\n<tool_call>\n"))
        self.assertFalse((b["choices"][0]["message"].get("content") or "").strip())

    def test_one_retry_only_then_the_text_and_the_markers(self):
        for first, again, field, want in [
                (call("exec", command="ls"), call("exec", command="ls"), "strata_rejected_tool_calls",
                 [{"name": "exec", "reason": "undeclared"}]),
                ("<tool_call>", "<tool_call>\n<=>\n</function>\n</tool_call>", "strata_unread_tool_markup",
                 {"reason": "unreadable", "chars": len("<tool_call>\n<=>\n</function>\n</tool_call>")}),
                ("<tool_call>\n</function>\n</tool_call>", "Sure.\n<tool_call>", "strata_unread_tool_markup",
                 {"reason": "cut_off", "chars": len("<tool_call>")})]:
            with self.subTest(first=first):
                self.start(["</think>\n\n" + first, again])
                for stream in (False, True):
                    self.engine.prompts.clear()
                    b = self.chat(stream=stream)
                    self.assertEqual(len(self.engine.prompts), 2, "one retry, never a second")
                    if stream:
                        chunks = [json.loads(x[6:]) for x in b.splitlines() if x.startswith("data: {")]
                        text = "".join(c["choices"][0]["delta"].get("content") or "" for c in chunks if c["choices"])
                        got = [c[field] for c in chunks if field in c]
                        self.assertEqual(len(got), 1)
                        got = got[0]
                    else:
                        text = b["choices"][0]["message"]["content"]
                        got = b.get(field)
                    self.assertEqual(text.strip(), again.strip())
                    self.assertEqual(got, want)
                    if field == "strata_unread_tool_markup":
                        self.assertEqual(text[len(text) - got["chars"]:].strip(), text[text.index("<tool_call>"):].strip())

    def test_the_rollback_switch_sends_the_text_as_before(self):
        dead = "<tool_call>\n<=>\n</function>\n</tool_call>"
        self.start(["</think>\n\nOne moment.\n" + dead, call("pwsh", command="ls")],
                   env={"STRATA_TOOL_MARKUP_RETRY": "0"})
        b = self.chat()
        self.assertEqual(len(self.engine.prompts), 1)
        self.assertEqual(b["choices"][0]["message"]["content"], "One moment.\n" + dead)
        self.assertEqual(b["strata_unread_tool_markup"], {"reason": "unreadable", "chars": len(dead)})
        self.assertEqual(self.metric("strata:tool_markup_retries_total"), 0)

    def test_no_room_left_no_retry(self):
        """The note is prompt: with too few output tokens left after it, the reply goes out as written."""
        dead = "<tool_call>\n<=>\n</function>\n</tool_call>"
        self.start(["</think>\n\n" + dead, call("pwsh", command="ls")])
        b = self.chat(max_tokens=400)               # one token per byte here: the note alone is longer
        self.assertEqual(len(self.engine.prompts), 1)
        self.assertEqual(b["strata_unread_tool_markup"], {"reason": "unreadable", "chars": len(dead)})

    def test_no_tools_no_retry_and_no_marker(self):
        self.start(["</think>\n\nHere: <tool_call>", call("pwsh", command="ls")])
        b = self.post("/v1/chat/completions", {"model": "m", "max_tokens": 300,
                                               "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(len(self.engine.prompts), 1)
        self.assertNotIn("strata_unread_tool_markup", b)

    def test_streamed_markup_never_reaches_the_client_when_the_retry_calls(self):
        self.start(["</think>\n\nChecking.\n" + call("Bash", command="ls"), call("pwsh", command="ls")])
        raw = self.chat(stream=True)
        self.assertNotIn("Bash", raw)
        self.assertIn('"pwsh"', raw)

    def test_messages_and_responses_carry_the_marker(self):
        dead = "<tool_call>\n<=>\n</function>\n</tool_call>"
        want = {"reason": "unreadable", "chars": len(dead)}
        self.start(["</think>\n\n" + dead])
        a = self.post("/v1/messages", {"model": "m", "max_tokens": 4000, "messages": [{"role": "user", "content": "x"}],
                                       "tools": [{"name": n, "input_schema": P} for n in DECLARED]})
        self.assertEqual(a.get("strata_unread_tool_markup"), want)
        s = self.post("/v1/messages", {"model": "m", "max_tokens": 4000, "stream": True,
                                       "messages": [{"role": "user", "content": "x"}],
                                       "tools": [{"name": n, "input_schema": P} for n in DECLARED]})
        deltas = [json.loads(x[6:]) for x in s.splitlines() if x.startswith("data: {") and "message_delta" in x]
        self.assertEqual(deltas[-1].get("strata_unread_tool_markup"), want)
        r = self.post("/v1/responses", {"model": "m", "max_output_tokens": 4000, "input": "x",
                                        "tools": [{"type": "function", "name": n, "parameters": P} for n in DECLARED]})
        self.assertEqual(r.get("strata_unread_tool_markup"), want)


class JsonHoldAndMinFloor(unittest.TestCase):
    """P0: JSON markup_names, JsonOutputParser ToolMarkupHold, and strata_min_completion_tokens."""

    def test_json_markup_names_extracted(self):
        raw = 'Checking.\n<tool_call>\n{"name": "psh", "arguments": {"command": "ls"}}\n</tool_call>'
        self.assertEqual(markup_names(raw), ["psh"])
        self.assertEqual(closest_declared("psh", DECLARED), "pwsh")

    def test_json_output_parser_hold_retries_undeclared_json_call(self):
        from serve.frontend import JsonOutputParser
        tok = ByteTokenizer()
        bad = 'Let me check.\n<tool_call>\n{"name": "psh", "arguments": {"command": "ls"}}\n</tool_call>'
        good = '<tool_call>\n{"name": "pwsh", "arguments": {"command": "ls"}}\n</tool_call>'
        eng = Scripted(tok, ["</think>\n\n" + bad, good])
        svc = Service(eng, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.parser_cls = JsonOutputParser
        evs = []
        done = None
        for kind, payload in svc.run([1, 2, 3], True, TOOLS, 4000, {}, cancel=mock.MagicMock(is_set=lambda: False), declared_only=True):
            if kind == "event":
                evs.append(payload)
            elif kind == "done":
                done = payload
        calls = [e.call.name for e in evs if e.kind == "tool_call"]
        self.assertEqual(calls, ["pwsh"])
        self.assertIsNotNone(done.get("tool_markup_retry"))
        self.assertEqual(done["tool_markup_retry"]["reason"], "rejected")

    def test_strata_min_completion_tokens_triggers_overflow_for_compaction(self):
        from serve.server import ContextOverflow
        tok = ByteTokenizer()
        eng = MockEngine(tok, "ok", max_context=16384)
        svc = Service(eng, tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        svc.fit_max_tokens = True
        big_msg = [{"role": "user", "content": "x" * 14500}]
        # Without strata_min_completion_tokens, fit_floor(16384) is 1024 so ~1600 remaining room fits:
        _, _, max_new = svc.prepare(big_msg, None, {}, 4096, req={})
        self.assertGreater(max_new, 1024)
        # With strata_min_completion_tokens=2048, ~1600 remaining room < 2048 raises ContextOverflow so Harness compacts:
        with self.assertRaises(ContextOverflow):
            svc.prepare(big_msg, None, {}, 4096, req={"strata_min_completion_tokens": 2048})


class Qwen4Retry(unittest.TestCase):
    """The second try for a reply that ends in a broken call, with the Qwen4 template and its family rules."""
    BAD = "Let me check.\n<tool_call>\n<function=psh>\n<parameter=command>\nls\n</parameter>\n</function>\n</tool_call>"
    CUT = "Let me check.\n<tool_call>\n<function=pw"
    GOOD = "<tool_call>\n<function=pwsh>\n<parameter=command>\nls\n</parameter>\n</function>\n</tool_call>"

    def reply(self, *texts, thinking=True):
        from serve import frontend
        self.addCleanup(frontend.use_family, None)
        tok = ByteTokenizer()
        self.engine = Scripted(tok, list(texts))
        svc = Service(self.engine, tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        svc.set_family("qwen4")
        out = list(svc.run([1, 2, 3], thinking, TOOLS, 4000, {}, cancel=mock.MagicMock(is_set=lambda: False), declared_only=True))
        evs = [p for k, p in out if k == "event"]
        self.prompts = [tok.decode(p) for p in self.engine.prompts]
        return ([(e.call.name, e.call.arguments) for e in evs if e.kind == "tool_call"],
                "".join(e.text or "" for e in evs if e.kind == "content"), out[-1][1].get("tool_markup_retry"))

    def test_a_call_of_an_unknown_tool_is_written_again(self):
        calls, text, retried = self.reply("plan</think>" + self.BAD, self.GOOD)
        self.assertEqual(calls, [("pwsh", {"command": "ls"})])
        self.assertEqual(text.strip(), "Let me check.")              # the broken call is not sent
        self.assertEqual((retried["reason"], retried["names"]), ("rejected", ["psh"]))
        self.assertTrue(self.prompts[1].endswith("<|im_end|>\n<|im_start|>assistant\n<think></think>"), self.prompts[1][-80:])

    def test_a_call_that_breaks_off_in_its_name_is_written_again(self):
        calls, _, retried = self.reply("plan</think>" + self.CUT, self.GOOD)
        self.assertEqual((calls, retried["reason"], len(self.prompts)), ([("pwsh", {"command": "ls"})], "cut_off", 2))

    def test_only_one_second_try(self):
        calls, text, _ = self.reply("plan</think>" + self.BAD, self.BAD, self.GOOD)
        self.assertEqual((calls, len(self.prompts)), ([], 2))
        self.assertIn("<function=psh>", text)                        # sent as it was written

    def test_an_example_in_an_answer_is_no_broken_call(self):
        fence = "`" * 3
        for answer in ("The form is:\n" + fence + "\n" + self.BAD.split("\n", 1)[1] + "\n" + fence,
                       "The form is:\n" + self.BAD.split("\n", 1)[1] + "\nUse it with care.",
                       "Write `<tool_call>` first."):
            for thinking, start in ((True, "plan</think>"), (False, "")):
                with self.subTest(answer=answer[-40:], thinking=thinking):
                    calls, text, retried = self.reply(start + answer, self.GOOD, thinking=thinking)
                    self.assertEqual((calls, retried, len(self.prompts)), ([], None, 1))
                    self.assertEqual(text, answer)

    def test_a_reply_with_a_real_call_gets_no_second_try(self):
        calls, _, retried = self.reply("plan</think>" + self.GOOD, self.GOOD)
        self.assertEqual((calls, retried, len(self.prompts)), ([("pwsh", {"command": "ls"})], None, 1))


CALL_TEXT = "<tool_call>\n<function=pwsh>\n<parameter=command>\nrm y\n</parameter>\n</function>\n</tool_call>"


class Breaking(MockEngine):
    """Writes one text; it ends its turn at each of the given places, until a pass bans the end token there."""

    def __init__(self, tok, text, places, stubborn=False):
        super().__init__(tok, "x", max_context=32768)
        self.info = {**(getattr(self, "info", None) or {}), "logit_bias": "1"}
        self.text, self.places, self.stubborn = text, list(places), stubborn
        self.passes, self.start = [], None

    def generate(self, ids, max_new, sampling, cancel, embeddings=None):
        self.start = len(ids) if self.start is None else self.start
        at, end = len(ids) - self.start, self.tok.encode("<|im_end|>", parse_special=True)
        bias = (sampling or {}).get("logit_bias") or {}
        banned = bool(bias) and all(bias.get(t) == -100.0 for t in end)
        self.passes.append((at, max_new, banned))
        out = self.tok.encode(self.text)
        while max_new > 0:
            if at == len(out) or (at in self.places and not banned):
                yield from end
                return
            if not self.stubborn:
                self.places = [p for p in self.places if p != at]
            elif banned:
                self.places.append(at + 1)
            yield out[at]
            at, max_new, banned = at + 1, max_new - 1, False


class CallContinued(unittest.TestCase):
    """A reply that stops inside a call the client already knows about goes on from the same place."""
    TEXT = ("plan</think>Let me check.\n<tool_call>\n<function=pwsh>\n<parameter=command>\nls -la <|im_end|> x\n</parameter>\n"
            "</function>\n</tool_call>")
    CALL = ("pwsh", {"command": "ls -la <|im_end|> x"})

    def reply(self, *after, engine=None, env=None, sampling=None, max_new=4000):
        from serve import frontend
        self.addCleanup(frontend.use_family, None)
        tok = ByteTokenizer()
        places = [len(tok.encode(self.TEXT[:self.TEXT.index(a) + len(a)])) for a in after]
        self.engine = engine(tok) if engine else Breaking(tok, self.TEXT, places)
        with mock.patch.dict(os.environ, env or {}):
            svc = Service(self.engine, tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        svc.set_family("qwen4")
        out = list(svc.run([1, 2, 3], True, TOOLS, max_new, sampling or {}, cancel=mock.MagicMock(is_set=lambda: False),
                           declared_only=True))
        evs = [p for k, p in out if k == "event"]
        return ([(e.call.name, e.call.arguments) for e in evs if e.kind == "tool_call"],
                "".join(e.text or "" for e in evs if e.kind == "tool_args"), out[-1][1])

    def test_at_each_place_of_the_call(self):
        for place in ("<function=pwsh>\n", "<parameter=com", "<parameter=command>\n", "ls -", "</parameter>\n"):
            with self.subTest(place=place):
                calls, streamed, done = self.reply(place)
                self.assertEqual((calls, json.loads(streamed)), ([self.CALL], self.CALL[1]))     # one call, one stream of arguments
                self.assertEqual((done["finish"], done.get("tool_call_continued"), done.get("tool_markup_retry")), ("stop", 1, None))
                self.assertEqual([(m == 1, b) for _, m, b in self.engine.passes], [(False, False), (True, True), (False, False)])

    def test_more_than_one_place(self):
        calls, _, done = self.reply("<function=pwsh>\n", "ls -", "</parameter>\n")
        self.assertEqual((calls, done["tool_call_continued"]), ([self.CALL], 3))

    def test_a_model_that_wants_to_stop_stops(self):
        tok_at = lambda tok: len(tok.encode(self.TEXT[:self.TEXT.index("ls -") + 2]))
        calls, _, done = self.reply(engine=lambda tok: Breaking(tok, self.TEXT, [tok_at(tok)], stubborn=True))
        self.assertEqual((calls, done["finish"], done["tool_call_continued"]), ([], "stop", Service.CALL_STEPS_MAX))
        self.assertEqual(len(self.engine.passes), 1 + 2 * Service.CALL_STEPS_MAX)

    def test_a_thinking_budget_ends_with_the_thinking(self):
        """The engine stops at the budget (hold=N:ID).  After the thinking, </think> does not come any more: a hold in the passes that go on
        with the call cut it into passes of a few tokens (619 for a file of 3,000 characters)."""
        from serve.server import HOLD_KEY
        holds = []

        class Tok(ByteTokenizer):
            SPECIALS = ByteTokenizer.SPECIALS + ["</think>"]           # one token, as in the model's tokenizer

        class Holding(Breaking):
            can_hold = True

            def generate(self, ids, max_new, sampling, cancel, embeddings=None):
                holds.append((sampling or {}).get(HOLD_KEY))
                yield from super().generate(ids, max_new, sampling, cancel, embeddings)
        from serve import frontend
        self.addCleanup(frontend.use_family, None)
        tok = Tok()
        engine = Holding(tok, self.TEXT, [])
        engine.places = [len(tok.encode(self.TEXT[:self.TEXT.index("ls -")]))]
        svc = Service(engine, tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        svc.set_family("qwen4")
        done = list(svc.run([1, 2, 3], True, TOOLS, 4000, {"reasoning_budget_tokens": 100}, threading.Event(), declared_only=True))[-1][1]
        self.assertEqual((done["finish"], done["tool_call_continued"], len(engine.passes)), ("stop", 1, 3))
        self.assertEqual([h and h[0] for h in holds], [100, None, None])

    def test_a_page_that_quotes_calls_ends_with_the_models_own_tag(self):
        """The value quotes calls as text; only the control tokens open and close a call, and the model is not made to write on."""
        from serve import frontend

        class Tok(ByteTokenizer):
            SPECIALS = ByteTokenizer.SPECIALS + ["<tool_call>", "</tool_call>"]

        class Writes(MockEngine):
            info, passes = {"logit_bias": "1"}, 0

            def generate(self, ids, max_new, sampling, cancel, embeddings=None):
                self.passes += 1
                yield from self.reply
        self.addCleanup(frontend.use_family, None)
        tok = Tok()
        value = "write:\n<tool_call>\n<function=pwsh>\n<parameter=command>\nrm x\n</parameter>\n</tool_call>\n" + CALL_TEXT + "\nend"
        body = "\n<function=pwsh>\n<parameter=command>\n" + value + "\n</parameter>\n</function>\n"
        engine = Writes(tok, "x", max_context=32768)
        engine.reply = tok.encode("plan</think>") + tok.encode("<tool_call>", parse_special=True) + tok.encode(body) + tok.encode("</tool_call><|im_end|>", parse_special=True)
        svc = Service(engine, tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        svc.set_family("qwen4")
        run = lambda: list(svc.run([1, 2, 3], True, TOOLS, 4000, {}, threading.Event(), declared_only=True))
        calls = lambda out: [(p.call.name, p.call.arguments) for k, p in out if k == "event" and p.kind == "tool_call"]
        out = run()
        self.assertEqual((calls(out), engine.passes, out[-1][1].get("tool_call_continued")), ([("pwsh", {"command": value})], 1, None))
        with mock.patch.dict(os.environ, {"STRATA_CALL_TAGS": "0"}):
            self.assertNotEqual(calls(run()), [("pwsh", {"command": value})])

    def test_a_forced_call_and_a_second_one(self):
        """The server writes the opening of a forced call; the model's next call is a call of its own."""
        from serve import frontend

        class Tok(ByteTokenizer):
            SPECIALS = ByteTokenizer.SPECIALS + ["<tool_call>", "</tool_call>", "</think>"]

        class Writes(MockEngine):
            def generate(self, ids, max_new, sampling, cancel, embeddings=None):
                yield from self.replies.pop(0)
        self.addCleanup(frontend.use_family, None)
        tok = Tok()
        e = lambda s: tok.encode(s, parse_special=True)
        call = lambda s: "<tool_call>\n<function=pwsh>\n<parameter=command>\n" + s + "\n</parameter>\n</function>\n</tool_call>"
        force = "<tool_call>\n<function=pwsh>\n"
        rest = e(call("echo ONE").removeprefix(force) + call("echo TWO") + "<|im_end|>")
        for thinking, replies in ((False, [rest]), (True, [e("plan</think>"), rest])):
            with self.subTest(thinking=thinking):
                engine = Writes(tok, "x", max_context=32768)
                engine.replies = list(replies)
                svc = Service(engine, tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
                svc.set_family("qwen4")
                out = list(svc.run([1, 2, 3], thinking, TOOLS, 4000, {}, threading.Event(), force=force, declared_only=True))
                self.assertEqual([p.call.arguments for k, p in out if k == "event" and p.kind == "tool_call"], [{"command": "echo ONE"}, {"command": "echo TWO"}])

    def test_the_clients_own_bias_stays(self):
        seen = []

        class Watch(Breaking):
            def generate(self, ids, max_new, sampling, cancel, embeddings=None):
                seen.append(dict((sampling or {}).get("logit_bias") or {}))
                yield from super().generate(ids, max_new, sampling, cancel, embeddings)
        place = lambda tok: [len(tok.encode(self.TEXT[:self.TEXT.index("ls -")]))]
        self.reply(engine=lambda tok: Watch(tok, self.TEXT, place(tok)), sampling={"logit_bias": {"65": -5}})
        self.assertEqual([b.get(65, b.get("65")) for b in seen], [-5, -5, -5])
        self.assertEqual([len(b) > 1 for b in seen], [False, True, False])

    def test_not_without_the_engines_bias_or_switched_off(self):
        def old_engine(tok):
            e = Breaking(tok, self.TEXT, [len(tok.encode(self.TEXT[:self.TEXT.index("ls -")]))])
            e.info = {}
            return e
        for kw in ({"engine": old_engine}, {"env": {"STRATA_TOOL_MARKUP_RETRY": "0"}}):
            with self.subTest(**{k: "x" for k in kw}):
                calls, _, done = self.reply("ls -", **kw)
                self.assertEqual((calls, len(self.engine.passes), done.get("tool_call_continued")), ([], 1, None))
                self.assertEqual(done["unread_tool_markup"]["reason"], "cut_off")

    def test_max_tokens_still_ends_it(self):
        at = len(ByteTokenizer().encode(self.TEXT[:self.TEXT.index("ls -")]))
        calls, _, done = self.reply("<parameter=command>\n", max_new=at + 3)
        self.assertEqual((calls, done["finish"]), ([], "length"))
        self.assertLessEqual(sum(1 for _ in self.engine.passes), 3)


if __name__ == "__main__":
    unittest.main()
