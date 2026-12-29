"""The next prompt repeats the tokens that the model wrote, not another split of the same text (held_tokens.py).

    python -m pytest serve/test_held_tokens.py
"""
from __future__ import annotations

import random
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve import frontend  # noqa: E402
from serve.frontend import ChatTemplate  # noqa: E402
from serve.held_tokens import HeldTokens, same_until  # noqa: E402
from serve.server import MockEngine, Service  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SPECIAL = ["<|im_start|>", "<|im_end|>", "<|endoftext|>", "<think>", "</think>", "<tool_call>", "</tool_call>"]
WORDS = [" the", " there", "there", "th", "ere", "he", "re", " a", "ing", " answer", "answer", "an", "swer", "ok", "é", "你好", "你", "  ", "\n\n"]


class Tok:
    """A small tokenizer: 256 bytes, some longer pieces and the special tokens. It always takes the longest piece."""
    max_special_len = max(map(len, SPECIAL))

    def __init__(self):
        self.tokens = [bytes([b]) for b in range(256)] + [w.encode() for w in WORDS] + [s.encode() for s in SPECIAL]
        self.token_types = [1] * (256 + len(WORDS)) + [3] * len(SPECIAL)
        self.first_special = 256 + len(WORDS)
        self.pieces = sorted(((self.tokens[i], i) for i in range(256, self.first_special)), key=lambda p: -len(p[0]))

    def token_bytes(self, i):
        return self.tokens[i]

    def decode(self, ids, errors="replace"):
        return b"".join(self.tokens[i] for i in ids).decode("utf-8", errors)

    def encode(self, text, parse_special=False, plain=()):
        out, k = [], 0
        while k < len(text):
            hit = next((s for s in SPECIAL if text.startswith(s, k)), None) if parse_special else None
            if hit is not None and not any(a <= k < b for a, b in plain):
                out.append(self.first_special + SPECIAL.index(hit))
                k += len(hit)
                continue
            end = min([len(text)] + ([e for e in (text.find(s, k + 1) for s in SPECIAL) if e > 0] if parse_special else []))
            raw = text[k:end].encode()
            while raw:
                piece = next(((p, i) for p, i in self.pieces if raw.startswith(p)), (raw[:1], raw[0]))
                out.append(piece[1])
                raw = raw[len(piece[0]):]
            k = end
        return out

    def other_split(self, ids, rng, share=0.3):
        """The same text with some tokens written as shorter ones, as a model can sample them."""
        out = []
        for t in ids:
            if 256 <= t < self.first_special and rng.random() < share:
                raw = self.tokens[t]
                cut = rng.randrange(1, len(raw)) if len(raw) > 1 else 0
                for part in (raw[:cut], raw[cut:]):
                    whole = next((i for p, i in self.pieces if p == part), None)
                    out += [whole] if whole is not None else list(part)
            else:
                out.append(t)
        return out


class Align(unittest.TestCase):
    def setUp(self):
        self.tok = Tok()
        self.held = HeldTokens.for_tokenizer(self.tok)

    def test_the_kept_split_comes_back(self):
        prompt = self.tok.encode("<|im_start|>user\nhi<|im_end|>\n<|im_start|>assistant\n<think>", parse_special=True)
        th, ere = self.tok.encode("th"), self.tok.encode("ere")
        reply = self.tok.encode("is it ") + th + ere + self.tok.encode(" ok")
        self.held.remember(prompt + reply)
        nxt = self.tok.encode(self.tok.decode(prompt + reply) + "<|im_end|>\n<|im_start|>user\nmore", parse_special=True)
        self.assertNotEqual(nxt[:len(prompt + reply)], prompt + reply)       # one token "there": another split
        got, places = self.held.align(nxt)
        self.assertEqual((got[:len(prompt + reply)], places), (prompt + reply, 1))
        self.assertEqual(self.tok.decode(got), self.tok.decode(nxt))

    def test_an_exact_continuation_is_not_touched(self):
        ids = self.tok.encode("a there b", parse_special=True)
        self.held.remember(ids)
        nxt = ids + self.tok.encode(" ok")
        got, places = self.held.align(nxt)
        self.assertIs(got, nxt)
        self.assertEqual(places, 0)

    def test_a_quoted_tag_never_becomes_a_control_token(self):
        end = self.tok.encode("</think>", parse_special=True)
        plain = self.tok.encode("</think>")
        self.held.remember(self.tok.encode("say ") + end + self.tok.encode(" ok"))
        nxt = self.tok.encode("say ") + plain + self.tok.encode(" ok")
        self.assertEqual(self.held.align(nxt), (nxt, 0))
        self.held.remember(self.tok.encode("say ") + plain + self.tok.encode(" ok"))
        nxt = self.tok.encode("say ") + end + self.tok.encode(" ok")
        self.assertEqual(self.held.align(nxt), (nxt, 0))

    def test_any_prompt_keeps_its_text(self):
        """Random conversations, splits, edits and several kept streams: the text and the special tokens never change."""
        rng = random.Random(20261227)
        parts = WORDS + SPECIAL + ["x", ".", " 1", "\n", "ü"]
        used = 0
        for _ in range(1500):
            text = "".join(rng.choice(parts) for _ in range(rng.randrange(1, 60)))
            ids = self.tok.encode(text, parse_special=True)
            self.held.remember(self.tok.other_split(ids, rng))
            new = text
            if rng.random() < 0.5:                       # the client changed something
                k = rng.randrange(len(new) + 1)
                new = new[:k] + rng.choice(["", "!", " the"]) + new[k + rng.randrange(3):]
            nxt = self.tok.encode(new + rng.choice(["", " ok", "<|im_end|>"]), parse_special=True)
            got, places = self.held.align(list(nxt))
            used += places > 0
            self.assertEqual(self.tok.decode(got), self.tok.decode(nxt))
            special = lambda v: [t for t in v if t >= self.tok.first_special]
            self.assertEqual(special(got), special(nxt))
        self.assertGreater(used, 300)

    def turn(self, role, text):
        return f"<|im_start|>{role}\n{text}<|im_end|>\n"

    def test_white_space_at_a_tag_of_a_reply_is_the_models(self):
        """The template trims the parts of a reply; what the model wrote there comes back, and nothing else changes."""
        e = lambda text: self.tok.encode(text, parse_special=True)
        start = self.turn("system", "ok") + self.turn("user", "hi") + "<|im_start|>assistant\n<think>"
        for wrote, back in (("a plan\n</think>the answer", "a plan</think>the answer"),
                            ("\n\na plan </think>\n\nthe answer\n", "a plan</think>the answer"),
                            ("</think>look\n\n<tool_call>x</tool_call>\n<tool_call>y</tool_call>\n",
                             "</think>look<tool_call>x</tool_call><tool_call>y</tool_call>")):
            with self.subTest(wrote=wrote):
                self.held.streams.clear()
                held = e(start) + e(wrote)
                self.held.remember(held)
                rest = "<|im_end|>\n" + self.turn("user", "more ")
                got, places = self.held.align(e(start + back + rest))
                self.assertEqual(got, held + e(rest))
                self.assertGreater(places, 0)
                again = held + e(rest) + e("<|im_start|>assistant\n<think>th") + e("ere </think> ok")      # ... in every later turn too
                self.held.remember(again)
                got, _ = self.held.align(e(start + back + rest + "<|im_start|>assistant\n<think>there</think>ok" + rest))
                self.assertEqual(got, again + e(rest))

    def test_white_space_of_a_message_is_the_clients(self):
        e = lambda text: self.tok.encode(text, parse_special=True)
        example = "write <tool_call>x</tool_call>\n\nthe answer "           # a template shows the form of a call in the system turn
        for role in ("system", "user", "tool"):
            for old, new in ((example, example.strip()), (example.strip(), example), ("hi ", "hi"), ("<think> a</think>", "<think>a</think>")):
                with self.subTest(role=role, old=old):
                    self.held.streams.clear()
                    self.held.remember(e(self.turn(role, old) + "<|im_start|>assistant\n<think>ok"))
                    nxt = e(self.turn(role, new) + "<|im_start|>assistant\n<think>")
                    self.assertEqual(self.tok.decode(self.held.align(nxt)[0]), self.tok.decode(nxt))

    def test_a_tag_that_the_model_quoted(self):
        """As text or as the control token: the prompt has what the model wrote, in its own turns only."""
        e, plain = (lambda text: self.tok.encode(text, parse_special=True)), self.tok.encode
        start = e(self.turn("user", "hi") + "<|im_start|>assistant\n<think>")
        ends = e("<|im_end|>\n" + self.turn("user", "more"))
        for wrote, back in ((plain("a <tool_call> b"), e("a <tool_call> b")), (e("a <tool_call> b"), plain("a <tool_call> b")),
                            (e("a </think> b"), plain("a </think> b"))):
            self.held.streams.clear()
            self.held.remember(start + wrote)
            self.assertEqual(self.held.align(start + back + ends)[0], start + wrote + ends)
            for role in ("user", "system", "tool"):                    # never in a message
                self.held.streams.clear()
                head = e("<|im_start|>" + role + "\n")
                self.held.remember(head + wrote + ends)
                self.assertEqual(self.held.align(head + back + ends)[0][:len(head + back)], head + back)
        self.held.streams.clear()
        self.held.remember(start + e("a <|im_end|> b"))                 # and never the end of a turn
        nxt = start + plain("a <|im_end|> b") + ends
        self.assertEqual(self.held.align(nxt)[0], nxt)

    def test_another_text_in_a_reply_is_the_clients(self):
        e = lambda text: self.tok.encode(text, parse_special=True)
        start = self.turn("user", "hi") + "<|im_start|>assistant\n<think>"
        self.held.remember(e(start + "a  plan\n</think>the answer<tool_call> x</tool_call>"))
        for back in ("a plan</think>the answer<tool_call> x</tool_call>", "a  plan</think>the answer!<tool_call> x</tool_call>",
                     "a  plan</think>the answer<tool_call>x</tool_call>", "a  plan</think>the answer"):
            nxt = e(start + back + "<|im_end|>\n" + self.turn("user", "more"))
            self.assertEqual(self.tok.decode(self.held.align(nxt)[0]).replace("plan\n", "plan"), self.tok.decode(nxt))

    def test_a_long_conversation(self):
        rng = random.Random(1)
        ids = self.tok.encode(" the answer there is ok\n" * 6000, parse_special=True)
        kept = self.tok.other_split(ids, rng, share=0.001)
        self.held.remember(kept)
        got, places = self.held.align(ids + self.tok.encode(" a"))
        self.assertEqual(got, kept + self.tok.encode(" a"))
        self.assertGreater(places, 5)

    def test_one_entry_for_each_conversation(self):
        a, b = self.tok.encode("one there"), self.tok.encode("two there")
        for n in range(4):
            self.held.remember(a + self.tok.encode(" ok" * n))
            self.held.remember(b + self.tok.encode(" ok" * n))
        self.assertEqual(len(self.held.streams), 2)
        for n in range(20):
            self.held.remember(self.tok.encode(f"{n} other"))
        self.assertEqual(len(self.held.streams), 8)

    def test_same_until(self):
        from array import array
        a = array("i", range(10000))
        b = array("i", range(10000))
        self.assertEqual(same_until(a, 0, b, 0), 10000)
        b[9000] = 1
        self.assertEqual((same_until(a, 0, b, 0), same_until(a, 9001, b, 9001), same_until(a, 9000, b, 9000)), (9000, 999, 0))


class Scripted(MockEngine):
    """Writes the given ids, one list for each request, and keeps each prompt that it got."""

    def __init__(self, tok, replies):
        super().__init__(tok, "x", max_context=32768)
        self.replies, self.seen = list(replies), []

    def generate(self, ids, max_new, sampling, cancel, embeddings=None):
        self.seen.append(list(ids))
        yield from (self.replies[min(len(self.seen), len(self.replies)) - 1]
                    + self.tok.encode("<|im_end|>", parse_special=True))[:max_new]


class Server(unittest.TestCase):
    def setUp(self):
        self.addCleanup(frontend.use_family, None)
        self.tok = Tok()
        e = self.tok.encode
        self.reply = e("so ") + e("th") + e("ere") + e("</think>", parse_special=True) + e("the ") + e("an") + e("swer")
        self.engine = Scripted(self.tok, [self.reply])

    def service(self, env=None):
        with mock.patch.dict("os.environ", env or {}):
            svc = Service(self.engine, self.tok, ChatTemplate(ROOT / "tests/data/qwen4/chat_template.jinja"))
        svc.set_family("qwen4")
        return svc

    def ask(self, svc, messages, leave_after=None):
        cancel = threading.Event()
        ids, thinking, max_new = svc.prepare([dict(m) for m in messages], None, {}, 400, req={}, cancel=cancel)
        run = svc.run(ids, thinking, None, max_new, {}, cancel)
        for n, _ in enumerate(run):
            if leave_after is not None and n >= leave_after:
                run.close()
                break
        return ids

    HISTORY = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "the answer", "reasoning_content": "so there"},
               {"role": "user", "content": "more"}]

    def test_the_next_prompt_continues_what_the_engine_holds(self):
        svc = self.service()
        first = self.ask(svc, self.HISTORY[:1])
        held = first + self.reply + self.tok.encode("<|im_end|>", parse_special=True)
        second = self.ask(svc, self.HISTORY)
        self.assertEqual(second[:len(held)], held)
        third = self.ask(svc, self.HISTORY + [{"role": "assistant", "content": "the answer", "reasoning_content": "so there"},
                                              {"role": "user", "content": "again"}])
        held = second + self.reply + self.tok.encode("<|im_end|>", parse_special=True)
        self.assertEqual(third[:len(held)], held)                       # both replies, each as it was written

    def test_white_space_beside_the_tags(self):
        """Through the template of Qwen4: the reply has line breaks that the template does not write.  The client sends the thinking back, or not."""
        e = self.tok.encode
        self.engine.replies = [e("\nso there\n") + e("</think>", parse_special=True) + e("\n\nthe answer\n")]
        for sent in (self.HISTORY, [self.HISTORY[0], {"role": "assistant", "content": "the answer"}, self.HISTORY[2]]):
            with self.subTest(thinking_sent="reasoning_content" in sent[1]):
                svc = self.service()
                first = self.ask(svc, self.HISTORY[:1])
                held = first + self.engine.replies[0] + e("<|im_end|>", parse_special=True)
                self.assertEqual(self.ask(svc, sent)[:len(held)], held)

    def test_the_count_and_a_shared_prefix_are_those_of_the_ids_that_are_sent(self):
        """The model splits a text into more tokens than the tokenizer: the token count, the room and `strata_prefix` go by the kept ids."""
        svc = self.service()
        self.ask(svc, self.HISTORY[:1])
        req = {"strata_prefix": {"messages": 2}}
        cancel = threading.Event()
        sent = [dict(m) for m in self.HISTORY]
        ids, _, _ = svc.prepare([dict(m) for m in sent], None, {}, 400, req=req, cancel=cancel)
        self.assertEqual(svc.count_prompt([dict(m) for m in sent], None, {}), len(ids))
        plain = svc.encode_prompt([dict(m) for m in sent], None, {})
        self.assertGreater(len(ids), len(plain))
        n = req["strata_prefix"]["tokens"]
        head = self.tok.decode(ids[:n])
        self.assertTrue(head.endswith("the answer<|im_end|>\n"), head[-40:])      # the first two messages, whole
        svc.fit_max_tokens = False                       # all the room that the count leaves is accepted
        room = svc.engine.max_context - 8 - len(ids)
        self.assertEqual(svc.prepare([dict(m) for m in sent], None, {}, room, req={}, cancel=cancel)[2], room)

    def test_a_call_right_behind_a_code_block(self):
        """The tag was sent as text of the answer: the next prompt had it twice, and the reply was read again."""
        e = lambda text: self.tok.encode(text, parse_special=True)
        answer = "so:\n" + "`" * 3 + "\nx\n" + "`" * 3
        self.engine.replies = [e("ok</think>" + answer + "<tool_call>\n<function=run>\n<parameter=a>\nx\n</parameter>\n</function>\n</tool_call>")]
        tools = [{"name": "run", "description": "", "parameters": {"type": "object", "properties": {"a": {"type": "string"}}}}]
        svc = self.service()
        cancel = threading.Event()
        ids, thinking, max_new = svc.prepare([dict(self.HISTORY[0])], tools, {}, 400, req={}, cancel=cancel)
        evs = [p for k, p in svc.run(ids, thinking, tools, max_new, {}, cancel, declared_only=True) if k == "event"]
        call = next(ev.call for ev in evs if ev.kind == "tool_call")
        self.assertEqual("".join(ev.text for ev in evs if ev.kind == "content"), answer)
        messages = [self.HISTORY[0], {"role": "assistant", "content": answer, "reasoning_content": "ok",
                                      "tool_calls": [{"id": call.id, "function": {"name": "run", "arguments": call.arguments}}]},
                    {"role": "tool", "tool_call_id": call.id, "content": "done"}]
        nxt, _, _ = svc.prepare([dict(m) for m in messages], tools, {}, 400, req={}, cancel=threading.Event())
        held = list(ids) + self.engine.replies[0] + e("<|im_end|>")
        self.assertEqual(nxt[:len(held)], held)

    def test_switched_off(self):
        svc = self.service({"STRATA_REPLY_TOKENS": "0"})
        first = self.ask(svc, self.HISTORY[:1])
        second = self.ask(svc, self.HISTORY)
        self.assertNotEqual(second[:len(first) + len(self.reply)], first + self.reply)

    def test_a_client_that_left(self):
        """The part of the reply that was written before the client left is kept too."""
        svc = self.service()
        first = self.ask(svc, self.HISTORY[:1], leave_after=3)
        self.assertEqual(list(svc.held_tokens.streams[0])[:len(first)], first)
        self.assertGreater(len(svc.held_tokens.streams[0]), len(first))


if __name__ == "__main__":
    unittest.main()
