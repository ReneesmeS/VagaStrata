"""serve/test_restore_reasoning.py - an answer sent back without its thinking gets the thinking this server wrote for it
(mock engine, no GPU).

The template keeps a turn's thinking (preserve_thinking), and OpenAI chat clients drop reasoning_content from the
history, so the next prompt left the conversation cache at that turn and the whole answer was read again.

    python -m unittest serve.test_restore_reasoning -v
"""
from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve import frontend  # noqa: E402
from serve.frontend import ChatTemplate  # noqa: E402
from serve.server import NEAR_LIMIT, ByteTokenizer, MockEngine, Service, serve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class RestoreReasoning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tok = ByteTokenizer()
        cls.engine = MockEngine(cls.tok, "<think>\nmy private plan\n</think>\n\nthe answer", max_context=8192)
        cls.svc = Service(cls.engine, cls.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        cls.httpd = serve(cls.svc, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.svc.recent_reasoning.clear()

    def chat(self, messages, stream=False):
        req = urllib.request.Request(self.base + "/v1/chat/completions",
                                     data=json.dumps({"messages": messages, "stream": stream}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
        return self.tok.decode(self.engine.last_prompt)

    def test_dropped_thinking_comes_back(self):
        for stream in (False, True):
            with self.subTest(stream=stream):
                self.svc.recent_reasoning.clear()
                self.chat([{"role": "user", "content": "q1"}], stream)
                prompt = self.chat([{"role": "user", "content": "q1"}, {"role": "assistant", "content": "the answer"},
                                    {"role": "user", "content": "q2"}], stream)
                self.assertIn("<think>\nmy private plan\n</think>\n\nthe answer", prompt)

    def test_client_thinking_and_unknown_answers_stay(self):
        self.chat([{"role": "user", "content": "q1"}])
        prompt = self.chat([{"role": "user", "content": "q1"},
                            {"role": "assistant", "content": "the answer", "reasoning_content": "theirs"},
                            {"role": "user", "content": "q2"}])
        self.assertIn("<think>\ntheirs\n</think>\n\nthe answer", prompt)
        prompt = self.chat([{"role": "user", "content": "q1"}, {"role": "assistant", "content": "another answer"},
                            {"role": "user", "content": "q2"}])
        self.assertIn("<think>\n\n</think>\n\nanother answer", prompt)


class RestoreReasoningSameAnswer(unittest.TestCase):
    """Two replies with the same answer and different thinking: each turn of the history gets its own back (one key
    for both gave the older turn the newer thinking, and the prompt left the cache at the older turn)."""

    @classmethod
    def setUpClass(cls):
        cls.tok = ByteTokenizer()
        cls.engine = MockEngine(cls.tok, ["<think>\nplan one\n</think>\n\nok", "<think>\nplan two\n</think>\n\nok"],
                                max_context=8192)
        cls.svc = Service(cls.engine, cls.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        cls.httpd = serve(cls.svc, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.svc.recent_reasoning.clear()
        self.engine.turns, self.engine.script = 0, self.engine.scripts[0]

    def chat(self, messages):
        req = urllib.request.Request(self.base + "/v1/chat/completions", data=json.dumps({"messages": messages}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
        return self.tok.decode(self.engine.last_prompt)

    def test_each_turn_gets_its_own_thinking(self):
        u = lambda s: {"role": "user", "content": s}
        ok = {"role": "assistant", "content": "ok"}
        self.chat([u("first question")])
        self.chat([u("first question"), ok, u("second question")])
        prompt = self.chat([u("first question"), ok, u("second question"), ok, u("third question")])
        one, two = prompt.index("plan one"), prompt.index("plan two")
        self.assertLess(prompt.index("first question"), one)
        self.assertLess(one, prompt.index("second question"))
        self.assertLess(prompt.index("second question"), two)

    def test_a_turn_without_its_own_thinking_gets_none(self):
        u = lambda s: {"role": "user", "content": s}
        ok = {"role": "assistant", "content": "ok"}
        self.chat([u("question x")])   # this reply's thinking is remembered with "question x" before it
        prompt = self.chat([u("question y"), ok, u("question z")])   # an "ok" that no reply here wrote
        self.assertNotIn("plan", prompt)


class RestoreReasoningToolCall(unittest.TestCase):
    """A tool-call turn has no answer text: its thinking is found by the call (name and arguments)."""
    TOOLS = [{"type": "function", "function": {"name": "get", "description": "d",
                                               "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}}]

    @classmethod
    def setUpClass(cls):
        cls.tok = ByteTokenizer()
        cls.engine = MockEngine(cls.tok, "<think>\nplan the call\n</think>\n\n<tool_call>\n<function=get>\n<parameter=q>\nx\n"
                                         "</parameter>\n</function>\n</tool_call>", max_context=8192)
        cls.svc = Service(cls.engine, cls.tok, ChatTemplate(ROOT / "serve/chat_template.jinja"))
        cls.httpd = serve(cls.svc, port=0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def chat(self, messages):
        req = urllib.request.Request(self.base + "/v1/chat/completions",
                                     data=json.dumps({"messages": messages, "tools": self.TOOLS}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.loads(r.read())
        return body, self.tok.decode(self.engine.last_prompt)

    def test_tool_call_turn_gets_its_thinking(self):
        body, _ = self.chat([{"role": "user", "content": "find x"}])
        calls = body["choices"][0]["message"]["tool_calls"]
        _, prompt = self.chat([{"role": "user", "content": "find x"},
                               {"role": "assistant", "content": None, "tool_calls": calls},
                               {"role": "tool", "tool_call_id": calls[0]["id"], "content": "x is 1"}])
        self.assertIn("<think>\nplan the call\n</think>", prompt)


class RestoreReasoningQwen4(unittest.TestCase):
    """With the Qwen4 template, the next prompt starts with exactly what the engine holds."""

    def setUp(self):
        self.addCleanup(frontend.use_family, None)
        self.tok = ByteTokenizer()
        self.engine = MockEngine(self.tok, "a short plan</think>the answer", max_context=8192)
        self.svc = Service(self.engine, self.tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        self.svc.set_family("qwen4")

    def reply(self, messages):
        cancel = threading.Event()
        ids, thinking, max_new = self.svc.prepare([dict(m) for m in messages], None, {}, 200, req={}, cancel=cancel)
        out = list(self.svc.run(ids, thinking, None, max_new, {}, cancel))
        self.assertEqual(out[-1][0], "done")
        return self.tok.decode(ids)

    def history(self):
        return [{"role": "user", "content": "first"}, {"role": "assistant", "content": "the answer"},
                {"role": "user", "content": "second"}]

    def test_the_next_prompt_continues_the_held_stream(self):
        held = self.reply([{"role": "user", "content": "first"}]) + "a short plan</think>the answer<|im_end|>"
        self.assertTrue(self.reply(self.history()).startswith(held))

    def test_switched_off(self):
        self.svc.restore_reasoning = False
        self.reply([{"role": "user", "content": "first"}])
        self.assertIn("<think></think>the answer", self.reply(self.history()))

    def writes(self, text):
        self.engine.script = self.tok.encode(text + "<|im_end|>", parse_special=True)

    def long_talk(self, turns=12, context=4096, **more):
        """A client that drops the thinking, 300 characters for each turn -> [(the prompt's text, count_prompt of the same messages)]"""
        self.engine.max_context = context
        messages, seen = [], []
        for n in range(turns):
            self.writes(f"PLAN {n} " + "ab" * 150 + f"</think>Answer {n}.")
            messages.append({"role": "user", "content": f"Question {n}?"})
            counted = self.svc.count_prompt([dict(m) for m in messages], None, {})
            cancel = threading.Event()
            ids, thinking, max_new = self.svc.prepare([dict(m) for m in messages], None, {}, 1000, req={}, cancel=cancel, **more)
            out = list(self.svc.run(ids, thinking, None, max_new, {}, cancel))
            self.assertEqual((out[-1][1]["finish"], max_new), ("stop", 1000))
            seen.append((self.tok.decode(ids), counted, len(ids)))
            messages.append({"role": "assistant", "content": f"Answer {n}."})
        return seen

    def test_the_kept_thinking_never_costs_the_room_to_answer(self):
        """The client did not send that text, so it cannot shorten it: when the context is full, the prompt is the one that it sent."""
        seen = self.long_talk()
        with_it = [text.count("PLAN") for text, _, _ in seen]
        full = with_it.index(0, 1)
        self.assertEqual(with_it, list(range(full)) + [0] * (12 - full))       # all of it, or none: a prompt that changed at each turn would be read again
        self.assertGreater(full, 4)
        self.assertEqual([c for _, c, _ in seen], [n for _, _, n in seen])      # the token count is that of the prompt itself
        self.assertLess(max(n for text, _, n in seen if "PLAN" in text), int(4096 * NEAR_LIMIT))

    def test_the_kept_thinking_does_not_turn_the_thinking_off(self):
        """/v1/messages runs a request that does not ask for thinking without it when its prompt fills the context (#6460): the client's own text
        decides, not the text that the server put back."""
        self.engine.max_context = 32768
        httpd = serve(self.svc, port=0)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        messages, off = [], []
        for n in range(9):
            self.writes(f"PLAN {n} " + "ab" * 2000 + f"</think>Answer {n}.")
            messages.append({"role": "user", "content": f"Question {n}?"})
            req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/v1/messages", headers={"Content-Type": "application/json"},
                                         data=json.dumps({"messages": messages, "max_tokens": 6000}).encode())
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.loads(r.read())
            off.append("effort is set to off" in self.tok.decode(self.engine.last_prompt))
            messages.append({"role": "assistant", "content": "".join(b.get("text", "") for b in body["content"] if b["type"] == "text")})
        self.assertEqual(off, [False] * 9)
        self.assertNotIn("PLAN", self.tok.decode(self.engine.last_prompt))       # (the context was full on the way)

    def test_a_request_is_never_refused_for_it(self):
        self.svc.fit_max_tokens = False                       # max_tokens that does not fit is a 400 then
        self.long_talk()

    def test_a_thinking_of_the_clients_own_is_never_dropped(self):
        self.engine.max_context = 2048
        own = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a", "reasoning_content": "MINE " + "y" * 1500}, {"role": "user", "content": "r"}]
        ids, _, _ = self.svc.prepare([dict(m) for m in own], None, {}, 400, req={})
        self.assertIn("MINE", self.tok.decode(ids))
        self.assertEqual(self.svc.count_prompt([dict(m) for m in own], None, {}), len(ids))

    def test_the_room_with_pictures(self):
        """The tokens of a picture count too: they are in the prompt after the picture reader."""
        import tempfile

        class Reader:
            dir = None

            def encode_all(self, sources, cancel=None):
                (path := Path(self.dir) / "picture.bin").write_bytes(b"\0" * 16)
                return [(str(path), 4000) for _ in sources]
        with tempfile.TemporaryDirectory() as d:
            self.svc.vision = reader = Reader()
            reader.dir = d
            picture = {"type": "image", "source": "data:image/png;base64,"}
            messages = [{"role": "user", "content": "first"}]
            self.writes("PLAN " + "ab" * 750 + "</think>the answer")
            cancel = threading.Event()
            ids, thinking, _ = self.svc.prepare([dict(m) for m in messages], None, {}, 200, req={}, cancel=cancel)
            list(self.svc.run(ids, thinking, None, 3500, {}, cancel))
            messages += [{"role": "assistant", "content": "the answer"}, {"role": "user", "content": [{"type": "text", "text": "look"}, picture]}]
            for context, kept in ((16384, True), (6500, False)):
                with self.subTest(context=context):
                    self.engine.max_context = context
                    with mock.patch.object(self.svc, "_vision_all_cached", return_value=True):
                        ids, _, max_new = self.svc.prepare(json.loads(json.dumps(messages)), None, {}, 1000, req={}, cancel=threading.Event())
                    pad = self.tok.encode("<|image_pad|>", parse_special=True)[0]
                    self.assertEqual((ids.count(pad), max_new), (4000, 1000))
                    self.assertEqual("PLAN" in self.tok.decode([t for t in ids if t != pad]), kept)
                self.svc.drop_embeddings()

    def test_the_kept_thinking_is_bounded(self):
        self.svc.REASONING_KEEP_CHARS = 1000
        kept = self.svc.recent_reasoning
        for n in range(50):
            self.svc._remember_reasoning(b"thread", f"answer {n}", [], "x" * 100)
        self.assertEqual((len(kept), self.svc.recent_reasoning_chars), (10, 1000))
        for _ in range(100):                                  # the same reply to the same conversation: the newest
            self.svc._remember_reasoning(b"thread", "answer 49", [], "yy")
        self.assertEqual((len(kept), self.svc.recent_reasoning_chars), (10, sum(map(len, kept.values()))))
        self.assertEqual(kept[self.svc._turn_key(b"thread", self.svc._answer_key("answer 49"))], "yy")

    def test_two_turns_that_look_the_same(self):
        """An agent makes the same call twice and gets the same result: each turn gets its own thinking back."""
        call = {"id": "c", "function": {"name": "run", "arguments": {"a": "x"}}}
        turn = lambda: [{"role": "assistant", "content": "", "tool_calls": [dict(call)]}, {"role": "tool", "content": "exit 0"}]
        start = [{"role": "user", "content": "go"}]
        for n in range(3):                                    # the request of turn n, and the reply's thinking
            messages = start + [m for _ in range(n) for m in turn()]
            thread = self.svc._restore_reasoning(messages)
            self.svc._remember_reasoning(thread, "", [call], f"thought {n}")
        messages = start + [m for _ in range(3) for m in turn()]
        self.svc._restore_reasoning(messages)
        self.assertEqual([m["reasoning_content"] for m in messages if m["role"] == "assistant"], ["thought 0", "thought 1", "thought 2"])

    def test_a_changed_history_gets_no_thinking(self):
        thread = self.svc._restore_reasoning([{"role": "user", "content": "first"}])
        self.svc._remember_reasoning(thread, "ok", [], "plan")
        same = [{"role": "user", "content": [{"type": "text", "text": "first"}]}, {"role": "assistant", "content": "ok"}]
        self.svc._restore_reasoning(same)
        self.assertEqual(same[1].get("reasoning_content"), "plan")
        for other in ([{"role": "user", "content": "first!"}, {"role": "assistant", "content": "ok"}],
                      [{"role": "system", "content": "s"}, {"role": "user", "content": "first"}, {"role": "assistant", "content": "ok"}]):
            self.svc._restore_reasoning(other)
            self.assertNotIn("reasoning_content", other[-1])
        tools = [{"name": "run", "description": "", "parameters": {}}]
        other = [{"role": "user", "content": "first"}, {"role": "assistant", "content": "ok"}]
        self.svc._restore_reasoning(other, tools=tools)
        self.assertNotIn("reasoning_content", other[-1])

    def test_no_thinking_from_a_conversation_with_other_instructions(self):
        """Two conversations with the same words and different system messages: what the model thought under one never stands in the other."""
        talk = lambda system: [{"role": "system", "content": system}, {"role": "user", "content": "first"}]
        for system, plan in (("You are a pirate.", "PIRATE plan"), ("The secret word is plum.", "SECRET plan")):
            self.writes(plan + "</think>the answer")
            self.reply(talk(system))
        self.writes("x</think>y")
        again = self.reply(talk("You are a pirate.") + [{"role": "assistant", "content": "the answer"}, {"role": "user", "content": "second"}])
        self.assertEqual(("PIRATE plan" in again, "SECRET" in again), (True, False))


if __name__ == "__main__":
    unittest.main()
