"""A spent thinking budget on Qwen4-35B-A3B: the next turn's history continues the stream the engine holds.

The Qwen4 template writes an answer as `<think>` + the reasoning (trimmed) + `</think>` + the answer (trimmed), with no line break around the
tag.  The Qwen form's wrap-up (`...answer.\\n</think>\\n\\n`) put tokens into the stream that the next turn's history never renders, so every
turn after a spent budget read its whole prompt again.  No engine, no tokenizer: the rendered text is compared, through Service.render_prompt
with the vendored template (tests/data/qwen4/chat_template.jinja).

    python -m pytest serve/test_qwen4_wrap_up.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1]
if str(TERMINAL) not in sys.path:
    sys.path.insert(0, str(TERMINAL))

from serve import frontend as FE  # noqa: E402
from serve import qwen4_dialect as D  # noqa: E402
from serve import server  # noqa: E402
from serve.server_parts.base import REASONING_WRAP_UP  # noqa: E402

DATA = TERMINAL / "tests" / "data" / "qwen4"
FIRST = [{"role": "user", "content": "Which is larger, 17*23 or 19*21?"}]
THOUGHT = "17*23 = 391 and 19*21 = 399, so the second one is larger. Let me check 19*21 once more: 20*21 = 420"
ANSWER = "19×21 = 399 is larger than 17×23 = 391."
LOW = {"reasoning_effort": "low"}


class Qwen4WrapUp(unittest.TestCase):
    """The module state of frontend (use_family) is set for the test and put back."""

    @classmethod
    def setUpClass(cls):
        cls.ct = FE.ChatTemplate(DATA / "chat_template.jinja")

    def setUp(self):
        self.addCleanup(FE.use_family, None)

    def service(self, family):
        svc = object.__new__(server.Service)
        svc.template, svc.stop_ids = self.ct, set()
        svc.set_family(family)
        return svc

    def stream_and_next_turn(self, wrap):
        """The stream the engine holds after a wrapped-up reply, and the next turn's prompt built from what the client got back."""
        svc = self.service("qwen4")
        stream = svc.render_prompt(FIRST, None, LOW) + THOUGHT + wrap + ANSWER + "<|im_end|>"
        reasoning, _, content = (THOUGHT + wrap + ANSWER).partition("</think>")     # the parser's split: reasoning_content, content
        history = FIRST + [{"role": "assistant", "content": content, "reasoning_content": reasoning},
                           {"role": "user", "content": "Thanks. Now say OK."}]
        return stream, svc.render_prompt(history, None, LOW)

    def test_the_next_turn_continues_a_qwen4_wrap_up(self):
        stream, nxt = self.stream_and_next_turn(self.service("qwen4").wrap_up)
        self.assertTrue(nxt.startswith(stream), "the next turn's prompt does not start with the held stream")

    def test_the_qwen_form_wrap_up_breaks_the_next_turn(self):
        """What a Qwen4 reply after a spent budget did before: the line breaks around </think> are not in the rendered history."""
        stream, nxt = self.stream_and_next_turn(REASONING_WRAP_UP)
        self.assertFalse(nxt.startswith(stream))

    def test_the_family_sets_the_texts(self):
        q, other = self.service("qwen4"), self.service(None)
        self.assertEqual((q.wrap_up, q.think_close, q.call_gap, q.no_thinking),
                         (D.REASONING_WRAP_UP, "</think>", 0, "<think></think>"))
        self.assertEqual((other.wrap_up, other.think_close, other.call_gap, other.no_thinking),
                         (REASONING_WRAP_UP, "\n</think>\n\n", 2, "<think>\n\n</think>\n\n"))

    def test_a_forced_call_after_the_thinking_continues_the_stream(self):
        """tool_choice: the server writes the call's opening where the thinking ended."""
        svc = self.service("qwen4")
        call = "<tool_call>\n<function=get>\n<parameter=q>\nx\n</parameter>\n</function>\n</tool_call>"
        stream = svc.render_prompt(FIRST, None, LOW) + THOUGHT + "</think>" + "\n" * svc.call_gap + call + "<|im_end|>"
        history = FIRST + [{"role": "assistant", "content": "", "reasoning_content": THOUGHT,
                            "tool_calls": [{"function": {"name": "get", "arguments": {"q": "x"}}}]},
                           {"role": "tool", "content": "1"}]
        self.assertTrue(svc.render_prompt(history, None, LOW).startswith(stream))

    def test_a_reply_without_thinking_opens_as_the_template_does(self):
        svc = self.service("qwen4")
        self.assertTrue(svc.render_prompt(FIRST, None, {"enable_thinking": False}).endswith("<|im_start|>assistant\n" + svc.no_thinking))


if __name__ == "__main__":
    unittest.main()
