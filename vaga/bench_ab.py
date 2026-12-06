#!/usr/bin/env python3
"""Run two benchmark setups in a balanced order (A, B, B, A, A, B), then compare them.

Usage (from the repository folder, with the .venv Python):

    python vaga/bench_ab.py --a "<bench.py options of A>" --b "<bench.py options of B>" [--runs 3]
                             [--prompt-tokens 4096] [--pair settings|prompt]

Example (write paths with "/"):

    python vaga/bench_ab.py --a "--config C:/cfg/vaga-256k.json --label vaga" \
                             --b "--config C:/cfg/llama-256k.json --label llama" --pair prompt

The balanced order stops heat and the Windows file cache from favouring one setup. Each run is one call of
vaga/bench.py (one prompt length, one repeat). --pair prompt compares runs of the same prompt length, also when
the two setups use different engines or options; --pair settings needs the same options. Without --pair, the script
takes settings when A and B differ only in their labels, else prompt.
"""
from __future__ import annotations

import argparse
import pathlib
import shlex
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bench          # noqa: E402
import bench_compare  # noqa: E402


def label_of(spec: list[str]) -> str:
    for i, s in enumerate(spec):
        if s == "--label" and i + 1 < len(spec):
            return spec[i + 1]
        if s.startswith("--label="):
            return s.split("=", 1)[1]
    sys.exit("each setup needs --label")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", required=True, help="the bench.py options of setup A, in one string")
    ap.add_argument("--b", required=True, help="the bench.py options of setup B, in one string")
    ap.add_argument("--runs", type=int, default=3, help="runs of each setup")
    ap.add_argument("--prompt-tokens", default="4096")
    ap.add_argument("--pair", choices=["settings", "prompt"], default=None)
    a = ap.parse_args()
    specs = {"a": shlex.split(a.a), "b": shlex.split(a.b)}
    order = (["a", "b", "b", "a"] * a.runs)[:2 * a.runs]
    print("order:", " ".join(x.upper() for x in order), flush=True)
    for step, which in enumerate(order, 1):
        print(f"--- run {step} of {len(order)}: {which.upper()}", flush=True)
        rc = bench.main(specs[which] + ["--prompt-tokens", a.prompt_tokens, "--repeat", "1"])
        if rc:
            return rc
    out = None
    for i, s in enumerate(specs["a"]):
        if s == "--out" and i + 1 < len(specs["a"]):
            out = specs["a"][i + 1]
    def unlabelled(spec: list[str]) -> list[str]:
        out_, skip = [], False
        for s in spec:
            if skip:
                skip = False
            elif s == "--label":
                skip = True
            elif not s.startswith("--label="):
                out_.append(s)
        return out_
    pair = a.pair or ("settings" if unlabelled(specs["a"]) == unlabelled(specs["b"]) else "prompt")
    argv = ["--a", label_of(specs["a"]), "--b", label_of(specs["b"]), "--pair", pair] + (["--file", out] if out else [])
    return bench_compare.main(argv)


if __name__ == "__main__":
    sys.exit(main())
