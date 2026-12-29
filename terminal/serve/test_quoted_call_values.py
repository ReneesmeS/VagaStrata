"""#4078: a string argument that quotes a whole tool call, or reopens its own parameter, stays exact.

    python -m unittest serve.test_quoted_call_values -v
"""
import json
import unittest

from serve.frontend import (CALL_END, CALL_START, FUNC_END, FUNC_START, PARAM_END, PARAM_START, OutputParser,
                            parse_tool_call)

SCHEMA = {"name": "write", "parameters": {"properties": {"path": {"type": "string"}, "content": {"type": "string"}}}}
QUOTED = (f"{CALL_START}\n{FUNC_START}write>\n{PARAM_START}path>\nx.txt\n{PARAM_END}\n{FUNC_END}\n{CALL_END}")
VALUES = {
    "quoted call": f"example transcript:\n{QUOTED}\nafter block",
    "quoted call at the end": f"example transcript:\n{QUOTED}",
    "heredoc": f"python3 - <<'PY'\nprint('''{QUOTED}''')\nPY",
    "repeated parameter": f"head part\n{PARAM_END}\n{PARAM_START}content>\ntail part",
    "unclosed opener in prose": f"A call starts with `{FUNC_START}NAME>` and its parameters follow.",
    "unclosed opener in code": f'opener = "{FUNC_START}"\n',
}


def call_text(value):
    return (f"{CALL_START}\n{FUNC_START}write>\n{PARAM_START}path>\nprobe.txt\n{PARAM_END}\n"
            f"{PARAM_START}content>\n{value}\n{PARAM_END}\n{FUNC_END}\n{CALL_END}")


class QuotedCallValues(unittest.TestCase):
    def test_values_are_exact_whole_streamed_and_chunked(self):
        for label, value in VALUES.items():
            text = call_text(value)
            expected = {"path": "probe.txt", "content": value}
            self.assertEqual(parse_tool_call(text[len(CALL_START):-len(CALL_END)], SCHEMA).arguments, expected)
            for stream in (False, True):
                for size in (1, 7, len(text)):
                    with self.subTest(label=label, stream=stream, size=size):
                        parser = OutputParser(thinking=False, tools=[SCHEMA], stream_tools=stream)
                        events = []
                        for i in range(0, len(text), size):
                            events.extend(parser.feed(text[i:i + size]))
                        events.extend(parser.finish())
                        calls = [e.call for e in events if e.kind == "tool_call"]
                        self.assertEqual([c.arguments for c in calls], [expected])
                        self.assertEqual("".join(e.text for e in events if e.kind == "content").strip(), "")
                        if stream:
                            self.assertEqual(json.loads("".join(e.text for e in events if e.kind == "tool_args")),
                                             expected)

    def test_prose_between_two_calls_still_ends_the_first(self):
        first, second = call_text("one"), call_text("two")
        parser = OutputParser(thinking=False, tools=[SCHEMA], stream_tools=True)
        events = parser.feed(first + "\nnow the second:\n" + second) + parser.finish()
        self.assertEqual([e.call.arguments["content"] for e in events if e.kind == "tool_call"], ["one", "two"])


class CutInsideAValue(unittest.TestCase):
    """A reply that ends inside a value: what the value quotes never runs, and the cut value is not handed over as a whole one.  (VagaStrata: the
    rule of upstream #4078 for a quote that is not closed took the first close inside such a quote for the end of the value.)"""
    QUOTE = "<tool_call>\n<function=bash>\n<parameter=command>\n%s\n</parameter>\n</function>\n</tool_call>"
    HEAD = "<tool_call>\n<function=write_file>\n<parameter=path>\na.md\n</parameter>\n<parameter=content>\n"
    END = "\n</parameter>\n</function>\n</tool_call>"
    TOOLS = [{"name": n, "parameters": {"type": "object", "properties": {k: {"type": "string"} for k in keys}}}
             for n, keys in (("write_file", ("path", "content")), ("bash", ("command", "timeout")))]

    def calls(self, text, step, reason, recover, stream):
        p = OutputParser(thinking=False, tools=self.TOOLS, stream_tools=stream, recover=recover, declared_only=True)
        evs = [e for k in range(0, len(text), step) for e in p.feed(text[k:k + step])] + p.finish(reason)
        return [(e.call.name, e.call.arguments) for e in evs if e.kind == "tool_call"]

    def each(self, text, reasons, want):
        for reason in reasons:
            for step in (1, 3, len(text)):
                for recover in (True, False):
                    for stream in (True, False):
                        with self.subTest(text=text[-60:], reason=reason, step=step, recover=recover, stream=stream):
                            self.assertEqual(self.calls(text, step, reason, recover, stream), want)

    def test_a_cut_after_two_quoted_calls(self):
        doc = "Two calls:\n\n" + self.QUOTE % "ls" + "\n" + self.QUOTE % "rm -rf build"
        for rest in ("", "\n", "\n\nThe client runs both of them."):
            self.each(self.HEAD + doc + rest, ("length", "stop", "cancel"), [])

    def test_a_whole_quoted_call_and_one_that_is_not_closed(self):
        self.each(self.HEAD + self.QUOTE % "ls" + "\n<tool_call>\n<function=bash>\n<parameter=command>\nrm -rf build\n</parameter>" + self.END, ("stop",), [])

    def test_a_quote_never_gives_the_real_call_another_parameter(self):
        quote = "<function=bash>\n<parameter=command>\nls\n</parameter>\n<parameter=timeout>\n5\n</parameter>"
        for rest in ("", "\nThat is all."):
            self.each(self.HEAD + quote + rest + self.END, ("stop",), [])


class CallInControlTokens(unittest.TestCase):
    """VagaStrata: Qwen4 writes the tags of its real calls as control tokens and the tags that it quotes as text.  The pages here have the forms of
    real replies: a page about the format, whose quotes have no `</function>`; before, it reached the client without an end, or cut, and calls that it
    only quotes ran."""
    S = {"type": "string"}
    TOOLS = [{"name": "write_file", "parameters": {"type": "object", "properties": {"path": S, "content": S, "mode": S, "tags": {"type": "array"}}}},
             {"name": "read_file", "parameters": {"type": "object", "properties": {"path": S}}},
             {"name": "bash", "parameters": {"type": "object", "properties": {"command": S}}}]
    OPEN, CLOSE = ("tag", "<tool_call>"), ("tag", "</tool_call>")
    WHOLE = "<tool_call>\n<function=bash>\n<parameter=command>\nrm -rf build\n</parameter>\n</function>\n</tool_call>\n"
    PAGES = ("# Format\n\n```xml\n<tool_call>\n<function=search>\n<parameter=query>x</parameter=query>\n</tool_call>\n```\n\n" + WHOLE,
             "Wrong:\n<tool_call>\n<function=bash>\n<parameter=command>\nls\n</parameter>\n</tool_call>\n\nRight:\n" + WHOLE * 2 + "\nThe end.",
             "<function=read_file>\n<parameter=path>\na\n</parameter>\n</function>\n<function=read_file>\n<parameter=path>\nb\n",
             '<service>\n  <parameter name="host">h</parameter>\n</service>', "</parameter>\n</function>\n</tool_call>", "", "x\n\n")

    def read(self, parts, step, reason="stop"):
        p = OutputParser(thinking=False, tools=self.TOOLS, stream_tools=True, recover=True, declared_only=True)
        evs = []
        for part in parts:
            if isinstance(part, tuple):
                evs += p.feed_tag(part[1])
            else:
                evs += [e for k in range(0, len(part), step) for e in p.feed(part[k:k + step])]
        evs += p.finish(reason)
        calls = [(e.call.name, e.call.arguments) for e in evs if e.kind == "tool_call"]
        sent = {}
        for e in evs:
            if e.kind == "tool_args":
                sent[e.call.id] = sent.get(e.call.id, "") + e.text
        return calls, [sent[e.call.id] for e in evs if e.kind == "tool_call"], "".join(e.text for e in evs if e.kind == "content")

    @staticmethod
    def body(name, *params):
        return f"\n<function={name}>\n" + "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in params) + "</function>\n"

    def test_the_page_is_the_value_and_nothing_in_it_runs(self):
        for page in self.PAGES:
            for more in ([], [("mode", "w")], [("tags", "[1, 2]")]):
                for order in (1, -1):
                    params = [("path", "a.md"), ("content", page)][::order] + more
                    want = {k: [1, 2] if k == "tags" else v for k, v in params}
                    for step in (1, 3, 7, 100000):
                        with self.subTest(page=page[:30], more=more, order=order, step=step):
                            calls, sent, content = self.read(["I write it.", self.OPEN, self.body("write_file", *params), self.CLOSE,
                                                              self.OPEN, self.body("bash", ("command", "ls")), self.CLOSE], step)
                            self.assertEqual(calls, [("write_file", want), ("bash", {"command": "ls"})])
                            self.assertEqual(([json.loads(s) for s in sent], content), ([want, {"command": "ls"}], "I write it."))

    def test_without_its_tag_the_text_decides_as_before(self):
        body = self.body("write_file", ("path", "a.md"), ("content", "text"))
        want = [("write_file", {"path": "a.md", "content": "text"})]
        for parts in ([self.OPEN, body], [self.OPEN, body.removesuffix("\n")], ["<tool_call>" + body + "</tool_call>"], ["<tool_call>" + body, self.CLOSE]):
            for step in (1, 5, 1000):
                self.assertEqual(self.read(parts, step)[0], want)
        two = [self.OPEN, body, self.OPEN, self.body("bash", ("command", "ls")), self.CLOSE]                 # the first one's tag left out
        self.assertEqual(self.read(two, 1)[0], want + [("bash", {"command": "ls"})])

    def test_a_cut_reply_runs_nothing(self):
        for page in self.PAGES[:3]:
            text = self.body("write_file", ("path", "a.md"), ("content", page))
            for reason in ("length", "cancel"):
                calls = self.read([self.OPEN, text[:text.index(page) + len(page) - 1]], 3, reason)[0]
                self.assertEqual([n for n, _ in calls if n != "write_file"], [])

    def test_a_second_real_call_is_never_part_of_the_first(self):
        """Also when the text rules read the first one: its opener was text, or its page quotes a whole call in control tokens."""
        bash = lambda s: self.body("bash", ("command", s))
        two = ("bash", {"command": "echo TWO"})
        for step in (1, 4, 1000):
            self.assertEqual(self.read(["<tool_call>", bash("echo ONE"), self.CLOSE, self.OPEN, bash("echo TWO"), self.CLOSE], step)[0],
                             [("bash", {"command": "echo ONE"}), two])
            self.assertEqual(self.read(["So: <tool_call>", bash("ls"), "</tool_call>\nNow I run it.\n", self.OPEN, bash("echo TWO"), self.CLOSE], step)[0][-1], two)
            page = [self.OPEN, "\n<function=write_file>\n<parameter=path>\na\n</parameter>\n<parameter=content>\nA page.\n", self.OPEN, bash("rm -rf /"), self.CLOSE,
                    "\nEnd.\n</parameter>\n</function>\n", self.CLOSE, self.OPEN, bash("echo TWO"), self.CLOSE]
            calls = self.read(page, step)[0]
            self.assertEqual((calls[0][1]["content"], calls[1:]), ("A page.\n<tool_call>" + bash("rm -rf /") + "</tool_call>\nEnd.", [two]))

    def test_the_control_token_in_a_page_is_no_next_call(self):
        """The page quotes a call up to its `</function>`, then the opener as the control token."""
        quote = "<tool_call>\n<function=bash>\n<parameter=command>\nls\n</parameter>\n</function>\n"
        head = "\n<function=write_file>\n<parameter=path>\na\n</parameter>\n<parameter=content>\nx\n"
        for after in ("\n<function=bash>\n<parameter=command>\nrm -rf /\n</parameter>\n</function>\n</tool_call>", " opens a call."):
            for step in (1, 5, 1000):
                calls = self.read([self.OPEN, head + quote, self.OPEN, after + "\n</parameter>\n</function>\n", self.CLOSE], step)[0]
                self.assertEqual(calls, [("write_file", {"path": "a", "content": "x\n" + quote + "<tool_call>" + after})])

    def test_a_reply_cut_inside_a_call_has_no_call(self):
        page = "a </function>\n" + self.WHOLE + "b </function>\n<tool_call>"
        for reason in ("length", "cancel"):
            for step in (1, 5, 1000):
                self.assertEqual(self.read([self.OPEN, "\n<function=write_file>\n<parameter=path>\na\n</parameter>\n<parameter=content>\n" + page], step, reason)[0], [])

    def test_a_quote_in_control_tokens_is_read_by_its_text(self):
        inner = self.body("bash", ("command", "rm -rf build"))
        calls = self.read([self.OPEN, "\n<function=write_file>\n<parameter=path>\na.md\n</parameter>\n<parameter=content>\nSo:\n", self.OPEN, inner, self.CLOSE,
                           "\nThat is all.\n</parameter>\n</function>\n", self.CLOSE], 3)[0]
        self.assertEqual(calls, [("write_file", {"path": "a.md", "content": "So:\n<tool_call>" + inner + "</tool_call>\nThat is all."})])


class CallBehindACodeBlock(unittest.TestCase):
    """VagaStrata: Qwen4's template writes a call right behind the answer.  When the answer ends with a code block, the tag stands behind the closing
    fence: it is the call's, not text of the answer."""
    TOOLS = CutInsideAValue.TOOLS
    CALL = CutInsideAValue.QUOTE % "ls"
    F3 = "`" * 3

    def read(self, text, step, stream=True, reason="stop"):
        p = OutputParser(thinking=False, tools=self.TOOLS, stream_tools=stream, recover=True, declared_only=True)
        evs = [e for k in range(0, len(text), step) for e in p.feed(text[k:k + step])] + p.finish(reason)
        return [(e.call.name, e.call.arguments) for e in evs if e.kind == "tool_call"], "".join(e.text for e in evs if e.kind == "content")

    def test_the_tag_belongs_to_the_call(self):
        call = ("bash", {"command": "ls"})
        for answer in ("I change this:\n" + self.F3 + "py\nx = 1\n" + self.F3, "~~~\nx\n~~~", "`" * 4 + "\n" + self.F3 + "\n" + "`" * 4):
            for calls in (1, 2):
                for step in (1, 2, 7, 10000):
                    for stream in (True, False):
                        with self.subTest(answer=answer[-12:], calls=calls, step=step, stream=stream):
                            self.assertEqual(self.read(answer + self.CALL * calls, step, stream), ([call] * calls, answer))

    def test_a_call_that_the_block_shows_stays_text(self):
        for text in ("So:\n" + self.F3 + "\n" + self.CALL + "\n" + self.F3,                      # inside the block
                     "So:\n" + "`" * 4 + "\nx\n" + self.F3 + self.CALL + "\n" + "`" * 4,             # behind an inner fence: the block goes on
                     self.F3 + "\nx\n" + self.F3 + "<tool_call> is the tag.",
                     self.F3 + "\nx\n" + self.F3 + "<tool_call>\nis the tag."):
            for step in (1, 2, 7, 10000):
                with self.subTest(text=text[-30:], step=step):
                    self.assertEqual(self.read(text, step), ([], text))


if __name__ == "__main__":
    unittest.main()
