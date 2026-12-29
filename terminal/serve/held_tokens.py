"""The tokens that the model wrote, kept for the next prompt of the conversation.

A client sends the conversation back as text, and the server encodes it again. The model can split a text otherwise than
the tokenizer does: it writes "th" + "ere" where the tokenizer has one token "there". The text is the same, the ids are
not. The prompt then leaves what the engine holds at that place. Qwen4's linear-attention state cannot go back to a place
inside a reply, so the engine reads the whole reply again (upstream reports #11149, #8166 and #9193; EXP-0033).

HeldTokens keeps the ids of the last requests: the prompt and the reply. `align` takes the ids of a new prompt. As far as
its text is that of a kept request, it gives the kept ids back. Ids are exchanged only for ids with the same bytes, and a
special token only stands for itself. So a tag that a message quotes (encoded as plain text) never becomes a control token.
In a reply, the model quotes a tag as text or, now and then, as the control token: there the kept ids say which one it was.

One difference in the text is allowed: white space that the model wrote beside a tag of its reply (a line break before
`</think>` or `<tool_call>`). The template of Qwen4 trims the thinking and the answer, so the text that comes back does not
have it, and what stands there in a prompt says nothing. There the kept ids are used too. This is never done in a system,
user or tool message.
"""
from __future__ import annotations

import threading
from array import array
from collections import deque

BLOCK = 4096            # ids compared at once
STRETCH = 1024          # bytes: two splits of one text come level again long before this
# the tags before and after a part of a reply that the template trims
PART_START = (b"<think>", b"</think>", b"</tool_call>")
PART_END = (b"</think>", b"<tool_call>", b"<|im_end|>")
TURN, REPLY = b"<|im_start|>", b"assistant\n"
QUOTED = (b"<think>", b"</think>", b"<tool_call>", b"</tool_call>")        # the tags that a reply can hold as text or as the control token


def same_until(a: array, i: int, b: array, j: int) -> int:
    """How many ids are the same from a[i] and b[j] on."""
    n, k = min(len(a) - i, len(b) - j), 0
    while k < n:
        step = min(BLOCK, n - k)
        if a[i + k:i + k + step] != b[j + k:j + k + step]:
            while a[i + k] == b[j + k]:
                k += 1
            return k
        k += step
    return k


class HeldTokens:
    def __init__(self, token_bytes, is_special, keep: int = 8):
        self.token_bytes, self.is_special = token_bytes, is_special
        self.streams: deque[array] = deque(maxlen=keep)
        self.lock = threading.Lock()

    @classmethod
    def for_tokenizer(cls, tok) -> "HeldTokens | None":
        """None for a tokenizer that cannot tell a token's bytes or its kind (the tests' byte tokenizer)."""
        types = getattr(tok, "token_types", None)
        if not types or not hasattr(tok, "token_bytes"):
            return None
        return cls(tok.token_bytes, lambda t: not 0 <= t < len(types) or types[t] in (3, 4))   # 3: control, 4: user defined

    def remember(self, ids) -> None:
        """The ids that the engine holds after a request: its prompt and what the model wrote."""
        new = array("i", ids)
        with self.lock:
            # a request that goes on from a kept one replaces it: one entry for each conversation
            for old in list(self.streams):
                if len(old) <= len(new) and new[:len(old)] == old:
                    self.streams.remove(old)
            self.streams.appendleft(new)

    def align(self, ids: list[int]) -> tuple[list[int], int]:
        """-> (the ids to send, how many places had another split). The same list when nothing changes."""
        new = array("i", ids)
        with self.lock:
            streams = list(self.streams)
        best = (0, 0, 0, None)                      # (ids of the new prompt covered, places, ids of the kept stream, stream)
        for held in streams:
            i, j, places = self._level(held, new)
            if j > best[0]:
                best = (j, places, i, held)
            if i == len(held) and places == 0:      # the prompt continues this stream as it is
                break
        j, places, i, held = best
        if not places:
            return ids, 0
        return held[:i].tolist() + ids[j:], places

    def covers(self, sent: list[int], start: list[int]) -> int:
        """How many of the ids that `align` returned hold the text of `start`, the first ids of the prompt that it got."""
        return self._level(array("i", sent), array("i", start))[0]

    def _level(self, held: array, new: array) -> tuple[int, int, int]:
        """(i, j, places): held[:i] and new[:j] have the same text (but for the white space of _part) and both end between two
        tokens, as far as the two texts are the same; `places`: how often their ids differed on the way."""
        i = j = places = 0
        while True:
            k = same_until(held, i, new, j)
            i, j = i + k, j + k
            if i == len(held) or j == len(new):
                return i, j, places
            ends = self._same_bytes(held, i, new, j) or self._part(held, i, new, j)
            if ends is None:
                return i, j, places                 # another text
            i, j, places = *ends, places + 1

    def _same_bytes(self, held: array, i: int, new: array, j: int) -> tuple[int, int] | None:
        """Other ids from held[i] and new[j] on: token by token until both wrote the same bytes -> where both go on."""
        x, y, p, q = b"", b"", i, j
        reply = None                                    # is this in a turn of the assistant?  asked at the first tag only
        while not x or x != y:
            ids, k = (held, p) if len(x) <= len(y) else (new, q)
            if k == len(ids):
                return None
            if self.is_special(ids[k]):
                if reply is None:
                    reply = self._in_reply(new, j - 1)
                if not reply or self.token_bytes(ids[k]) not in QUOTED:
                    return None
            if ids is held:
                x, p = x + self.token_bytes(held[p]), p + 1
            else:
                y, q = y + self.token_bytes(new[q]), q + 1
            if not (x.startswith(y) or y.startswith(x)) or len(x) > STRETCH:
                return None
        return p, q

    def _part(self, held: array, i: int, new: array, j: int) -> tuple[int, int] | None:
        """held[i] and new[j] stand in the same part of a reply (between the same two tags), and the two texts of the part differ only
        in the white space at its ends -> where the tag after the part stands in both."""
        a, b = self._tag_before(held, i), self._tag_before(new, j)
        if a < 0 or b < 0 or held[a] != new[b] or self.token_bytes(held[a]) not in PART_START or not self._in_reply(new, b):
            return None
        p, q = self._tag_from(held, i), self._tag_from(new, j)
        if q == len(new) or self.token_bytes(new[q]) not in PART_END:
            return None
        if p < len(held) and held[p] != new[q]:         # (the last kept reply has no tag after it: its end token is not kept)
            return None
        x, y = (b"".join(map(self.token_bytes, part)).decode("utf-8", "surrogateescape") for part in (held[a + 1:p], new[b + 1:q]))
        return (p, q) if x.strip() == y.strip() else None

    def _tag_before(self, ids: array, k: int) -> int:
        k -= 1
        while k >= 0 and not self.is_special(ids[k]):
            k -= 1
        return k

    def _tag_from(self, ids: array, k: int) -> int:
        while k < len(ids) and not self.is_special(ids[k]):
            k += 1
        return k

    def _in_reply(self, ids: array, k: int) -> bool:
        """Whether the tag ids[k] stands in a turn of the assistant."""
        while k >= 0 and self.token_bytes(ids[k]) != TURN:
            k = self._tag_before(ids, k)
        return k >= 0 and b"".join(map(self.token_bytes, ids[k + 1:k + 1 + len(REPLY)])).startswith(REPLY)
