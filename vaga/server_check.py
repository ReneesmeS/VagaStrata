#!/usr/bin/env python3
"""Check a running API server: the model list, the effort levels, a known answer, and a long prompt.

Usage (start the server first, see docs/RUN.md):

    python vaga/server_check.py [--url http://127.0.0.1:8080] [--needle-tokens 117000]

Checks:
1. GET /v1/models gives a model.
2. Effort `off`: a short answer with no reasoning.
3. Effort `low`: a timetable question with one correct answer (13:37).
4. Effort `high`: a short question; the write speed of the answer.
5. Effort `extreme` (not a valid word): HTTP 400.
6. With --needle-tokens N: a prompt of about N tokens (vaga/bench/prompt.txt, repeated) with a hidden code in the
   middle. The answer must hold the code. Then a second turn on the same prompt, which the server should read
   from its prompt cache.

The exit code is 0 when every check passes.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CODE = "violet-anchor-42"


def post(url: str, body: dict, timeout: float) -> tuple[int, dict, float]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read()), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, {}, time.time() - t0


def chat(base: str, messages: list[dict], effort: str | None, max_tokens: int, timeout: float):
    body = {"messages": messages, "max_tokens": max_tokens, "temperature": 0}
    if effort is not None:
        body["chat_template_kwargs"] = {"reasoning_effort": effort}
    return post(base + "/v1/chat/completions", body, timeout)


def text_of(res: dict) -> tuple[str, str]:
    msg = (res.get("choices") or [{}])[0].get("message", {})
    return msg.get("content") or "", msg.get("reasoning_content") or ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--needle-tokens", type=int, default=0, help="about this many prompt tokens; 0 skips the test")
    ap.add_argument("--timeout", type=float, default=1800)
    a = ap.parse_args()
    base = a.url.rstrip("/")
    results = []

    def record(name: str, ok: bool, detail: str):
        results.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)

    with urllib.request.urlopen(base + "/v1/models", timeout=30) as r:
        models = [m.get("id") for m in json.loads(r.read()).get("data", [])]
    record("models", bool(models), ", ".join(map(str, models)))

    code, res, dt = chat(base, [{"role": "user", "content": "Say hello in five words."}], "off", 64, a.timeout)
    content, reasoning = text_of(res)
    record("effort off", code == 200 and content.strip() != "" and reasoning.strip() == "",
           f"HTTP {code}, {dt:.1f} s, {content.strip()[:60]!r}")

    question = ("A train leaves at 12:55. The trip takes 42 minutes. At what time does the train arrive? "
                "Answer with the time only, in the form HH:MM.")
    code, res, dt = chat(base, [{"role": "user", "content": question}], "low", 4096, a.timeout)
    content, _ = text_of(res)
    record("effort low, known answer", code == 200 and "13:37" in content, f"HTTP {code}, {dt:.1f} s, {content.strip()[-40:]!r}")

    code, res, dt = chat(base, [{"role": "user", "content": "Name three prime numbers above 100."}], "high", 2048, a.timeout)
    n = (res.get("usage") or {}).get("completion_tokens", 0)
    record("effort high", code == 200 and n > 0, f"HTTP {code}, {n} tokens in {dt:.1f} s ({n / dt if dt else 0:.1f} tok/s, with the prompt)")

    code, _, _ = chat(base, [{"role": "user", "content": "Hi"}], "extreme", 16, 60)
    record("invalid effort", code == 400, f"HTTP {code}")

    if a.needle_tokens > 0:
        text = (ROOT / "vaga" / "bench" / "prompt.txt").read_text(encoding="utf-8")
        words = text.split()
        # about 1.85 tokens for each word of this text (13,488 tokens, 7,276 words)
        want_words = int(a.needle_tokens / 1.85)
        body = " ".join((words * (want_words // len(words) + 1))[:want_words])
        mid = len(body) // 2
        doc = body[:mid] + f"\n\nThe secret code is {CODE}.\n\n" + body[mid:]
        messages = [{"role": "user", "content": doc + "\n\nWhat is the secret code? Answer with the code only."}]
        code, res, dt = chat(base, messages, "off", 32, a.timeout)
        content, _ = text_of(res)
        usage = res.get("usage") or {}
        p = usage.get("prompt_tokens", 0)
        record("long prompt", code == 200 and CODE in content,
               f"HTTP {code}, {p} prompt tokens in {dt:.0f} s (about {p / dt if dt else 0:.0f} tok/s), {content.strip()!r}")
        messages += [{"role": "assistant", "content": content},
                     {"role": "user", "content": "Write the code again, then spell its first word letter by letter."}]
        code, res, dt = chat(base, messages, "off", 64, a.timeout)
        content, _ = text_of(res)
        record("next turn on the same prompt", code == 200 and CODE in content and dt < 60,
               f"HTTP {code}, {dt:.1f} s, {content.strip()[:60]!r}")

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
