"""VagaStrata: text that only quotes a tool call never becomes one.

Two upstream rules that find calls in unusual places took quoted text for a call, and the quoted command then ran:
  - #10203 (a call without `</parameter>` closers) ended a file's text at a quoted `</tool_call>` and ran the next quoted example.
    The rule is for Hy4-Flash and is not ported; test_a_file_that_quotes_calls holds that.
  - PR #10195 (a call glued to `</think>` behind a quote) did not ask if the quote opens or closes.
And a call glued to prose in the reasoning (#10174) is an act only when no answer follows the thinking.

    python -m unittest serve.test_parser_quoted_calls
"""
import json
import unittest

from serve.frontend import OutputParser

S = {"type": "string"}
TOOLS = [{"name": "write", "parameters": {"type": "object", "properties": {"path": S, "content": S}}},
         {"name": "bash", "parameters": {"type": "object", "properties": {"command": S}}}]


def call(name, **kw):
    body = "".join(f"<parameter={k}>\n{v}\n</parameter>\n" for k, v in kw.items())
    return f"<tool_call>\n<function={name}>\n{body}</function>\n</tool_call>"


def example(command):
    return "<tool_call>\n" + json.dumps({"name": "bash", "arguments": {"command": command}}) + "\n</tool_call>"


RM, LS = call("bash", command="rm -rf build"), call("bash", command="ls")
RUN_LS = [("bash", {"command": "ls"})]


class QuotedCalls(unittest.TestCase):
    def parse(self, text, thinking):
        """the calls and the answer text; the same for each size of the pieces, with the streamed arguments on and off"""
        seen = []
        for step in (1, 2, 7, 40, len(text)):
            for stream in (False, True):
                p = OutputParser(thinking=thinking, tools=TOOLS, stream_tools=stream, recover=True)
                ev = [e for k in range(0, len(text), step) for e in p.feed(text[k:k + step])] + p.finish("stop")
                calls = [(e.call.name, json.loads(e.call.arguments) if isinstance(e.call.arguments, str) else e.call.arguments)
                         for e in ev if e.kind == "tool_call"]
                seen.append((calls, "".join(e.text for e in ev if e.kind == "content").strip()))
        self.assertEqual([s for s in seen if s != seen[0]], [], "the result depends on the size of the pieces")
        return seen[0]

    def test_a_file_that_quotes_calls(self):
        one = "# How to call\n" + example("ls") + "\nThat is all."
        two = "# Examples\n" + example("ls") + "\nand\n" + example("rm -rf build") + "\nEnd."
        for content in (one, two, "```\n" + two + "\n```"):
            with self.subTest(content[:12]):
                self.assertEqual(self.parse(call("write", path="a.md", content=content), False)[0], [("write", {"path": "a.md", "content": content})])
                self.assertEqual(self.parse(call("write", path="a.md", content=content) + "\n" + LS, False)[0],
                                 [("write", {"path": "a.md", "content": content})] + RUN_LS)

    def test_a_quoted_end_of_the_thinking_with_a_call_is_a_quote(self):
        for a, b in (("`", "`"), ('"', '"'), ("'", "'"), ("(`", "`)"), ("a ` alone, then `", "`")):
            with self.subTest(a):
                calls, answer = self.parse(f"The template expects {a}</think>{RM}{b} at the end. Let me check.</think>Done.", True)
                self.assertEqual((calls, answer), ([], "Done."))

    def test_a_call_glued_to_the_end_of_the_thinking_behind_a_closed_quote_is_a_call(self):
        for text in ("I will do `code;`", 'I say "go"', "I use 'ls'"):
            with self.subTest(text):
                self.assertEqual(self.parse(f"{text}</think>{LS}", True)[0], RUN_LS)

    def test_a_call_glued_to_prose_in_the_reasoning(self):
        for end in ("", "</think>", "</think>\n\n"):
            with self.subTest("no answer follows", end=end):
                self.assertEqual(self.parse(f"Let me run it:{LS}{end}", True), (RUN_LS, ""))
        self.assertEqual(self.parse(f"The format is:{RM}</think>Here is the answer.", True), ([], "Here is the answer."))
        self.assertEqual(self.parse(f"The format is:{RM}</think>\n{LS}", True)[0], RUN_LS)          # an example, then the real call
        self.assertEqual(self.parse(f"The format is:{RM} as documented.</think>Done.", True), ([], "Done."))


if __name__ == "__main__":
    unittest.main()
