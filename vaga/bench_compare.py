#!/usr/bin/env python3
"""Compare two labels in the results file: speeds side by side, and where the outputs first differ.

Usage:

    python vaga/bench_compare.py --a <label A> --b <label B> [--pair settings|prompt] [--file research/data/bench.jsonl]

--pair settings (the default): runs pair up when they have the same prompt length, token count, engine options and
environment. --pair prompt: runs pair up by prompt length and token count only (two engines, or two settings).
Each speed is the median of the runs. "95% range" is the range of the change of the mean speed, in percent of A's
mean (Welch's t over the runs; it needs 2 runs or more of each label). "Same output" compares the greedy output
token IDs.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


#: options whose value is a file or folder: only their presence is part of a case, so two builds that read
#: their own copies of the same files still pair up
PATH_OPTIONS = {"--pack", "--native", "--native-dense-gguf", "--ple-gguf", "--expert-profile", "--mtp", "--tokens-file"}


def settings(args: list[str]) -> dict:
    """Option -> value ("on" for a switch, "file" for a path option)."""
    out, i = {}, 0
    while i < len(args):
        name = args[i]
        has_value = i + 1 < len(args) and not args[i + 1].startswith("--")
        out[name] = "file" if name in PATH_OPTIONS else (args[i + 1] if has_value else "on")
        i += 2 if has_value else 1
    return out


def case_key(r: dict, pair: str = "settings") -> tuple:
    if pair == "prompt":
        return (r["prompt_tokens"], r["max_new"], "{}", "{}")
    return (r["prompt_tokens"], r["max_new"], json.dumps(settings(r["args"]), sort_keys=True),
            json.dumps(r.get("env", {}), sort_keys=True))


def summary(s: dict, env: dict) -> str:
    """The settings a reader needs to tell the cases apart."""
    if not s:
        return "paired by prompt length"
    parts = [f"ctx {s.get('--max-context', s.get('--ctx-size', '-'))}",
             f"kv {s.get('--kv', s.get('--cache-type-k', 'fp16'))}", "MTP on" if "--mtp" in s else "MTP off"]
    parts += [f"{k}={v}" for k, v in env.items()]
    return ", ".join(parts)


def first_difference(x: list[int], y: list[int]) -> int | None:
    for i, (p, q) in enumerate(zip(x, y)):
        if p != q:
            return i
    return None if len(x) == len(y) else min(len(x), len(y))


def median(rows: list[dict], key: str):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return round(statistics.median(vals), 1) if vals else None


#: the 97.5% point of Student's t for some degrees of freedom (the two-sided 95% range)
T975 = [(1, 12.706), (2, 4.303), (3, 3.182), (4, 2.776), (5, 2.571), (6, 2.447), (7, 2.365), (8, 2.306),
        (9, 2.262), (10, 2.228), (12, 2.179), (15, 2.131), (20, 2.086), (30, 2.042), (60, 2.000), (120, 1.980),
        (math.inf, 1.960)]


def t975(df: float) -> float:
    """The 97.5% point of Student's t, interpolated in 1/df between the table values."""
    if df <= 1:
        return T975[0][1]
    for (d0, t0), (d1, t1) in zip(T975, T975[1:]):
        if d0 <= df <= d1:
            w = (1 / df - 1 / d1) / (1 / d0 - 1 / d1)
            return t1 + w * (t0 - t1)
    return T975[-1][1]


def welch(xa: list[float], xb: list[float]) -> tuple[float, float, float] | None:
    """The change of the mean from A to B and its 95% range (Welch's t), in percent of A's mean; None with fewer
    than 2 values on a side."""
    if len(xa) < 2 or len(xb) < 2:
        return None
    ma, mb = statistics.mean(xa), statistics.mean(xb)
    va, vb = statistics.variance(xa) / len(xa), statistics.variance(xb) / len(xb)
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(xa) - 1) + vb ** 2 / (len(xb) - 1)) if se > 0 else math.inf
    d, half = mb - ma, t975(df) * se
    return 100 * d / ma, 100 * (d - half) / ma, 100 * (d + half) / ma


def welch_text(r: tuple[float, float, float] | None) -> str:
    return f"{r[1]:+.1f} to {r[2]:+.1f}%" if r else "-"


def values(rows: list[dict], key: str) -> list[float]:
    return [r[key] for r in rows if r.get(key) is not None]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--pair", choices=["settings", "prompt"], default="settings")
    ap.add_argument("--file", default=str(ROOT / "research" / "data" / "bench.jsonl"))
    a = ap.parse_args(argv)
    rows = [json.loads(line) for line in open(a.file, encoding="utf-8") if line.strip()]
    rows = [r for r in rows if r.get("status") == "ok"]
    groups: dict[tuple, dict[str, list[dict]]] = {}
    for r in rows:
        if r["label"] in (a.a, a.b):
            groups.setdefault(case_key(r, a.pair), {}).setdefault(r["label"], []).append(r)
    pairs = [(k, g) for k, g in sorted(groups.items()) if a.a in g and a.b in g]
    if not pairs:
        print("no case has runs under both labels", file=sys.stderr)
        return 1
    print(f"| Prompt | Settings | Runs | Write {a.a} | Write {a.b} | Change | 95% range | Read {a.a} | Read {a.b} "
          f"| Change | 95% range | GPU peak C | Same output |")
    print("|---:|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---|")
    for (n, max_new, sets, env), g in pairs:
        wa, wb = median(g[a.a], "decode_tok_s"), median(g[a.b], "decode_tok_s")
        ra, rb = median(g[a.a], "prefill_tok_s"), median(g[a.b], "prefill_tok_s")
        wr = welch_text(welch(values(g[a.a], "decode_tok_s"), values(g[a.b], "decode_tok_s")))
        rr = welch_text(welch(values(g[a.a], "prefill_tok_s"), values(g[a.b], "prefill_tok_s")))
        change = lambda x, y: f"{(y / x - 1) * 100:+.1f}%" if x and y else "-"
        d = first_difference(g[a.a][0].get("output_ids", []), g[a.b][0].get("output_ids", []))
        same = "yes" if d is None else f"no, from token {d}"
        runs = f"{len(g[a.a])}+{len(g[a.b])}"
        temps = f"{median(g[a.a], 'gpu_temp_peak_c')} / {median(g[a.b], 'gpu_temp_peak_c')}"
        print(f"| {n} | {summary(json.loads(sets), json.loads(env))} | {runs} | {wa} | {wb} | {change(wa, wb)} "
              f"| {wr} | {ra} | {rb} | {change(ra, rb)} | {rr} | {temps} | {same} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
