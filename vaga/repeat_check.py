#!/usr/bin/env python3
"""Ask one VagaStrata server the same prompt several times, and check that the answers repeat.

Usage (from the repository folder, with the .venv Python):

    python vaga/repeat_check.py --config <run config> --label <name> [--prompt 43] [--times 3] [--max-new 8]
           [--drop-arg=--mtp] [--set-arg=--prompt-cache=0] [--env STRATA_PREFILL_CPU_SHARE=0]
           [--out research/data/repeat.jsonl]

A repeatable engine gives the same tokens and the same log probabilities in each request. The script shows the
first-token probabilities of each request, and it compares all tokens with those of request 1. The prompt is an index
of tools/bench/profile_corpus.json (43 is the trivia prompt of EXP-0010). --drop-arg, --set-arg and --env change a
copy of the run config, as in vaga/bench.py; the run config itself does not change. The server starts on port 8091.
It stops at the end, or when free RAM falls below 1.5 GiB. One JSON line goes to --out, also when the server fails.
research/EXP-0010 used this check: the same prompt gave P('##') 0.581, 0.731 and 0.530 in three requests.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vaga"))
import bench  # noqa: E402
import quality_check as qc  # noqa: E402

#: a start failure that research/EXP-0009 and EXP-0010 count
PINNED = "pinned-memory-exhausted"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="the run config JSON")
    ap.add_argument("--label", required=True, help="a name for this setting in the JSON line")
    ap.add_argument("--prompt", type=int, default=43)
    ap.add_argument("--times", type=int, default=3)
    ap.add_argument("--max-new", type=int, default=8)
    ap.add_argument("--drop-arg", action="append", default=[],
                    help="remove this engine option and its value; write it as --drop-arg=--name")
    ap.add_argument("--set-arg", action="append", default=[], help="set an engine option: --set-arg=--name=value")
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE for the engine's environment")
    ap.add_argument("--out", default=str(ROOT / "research" / "data" / "repeat.jsonl"))
    a = ap.parse_args()
    prompt = json.loads(qc.CORPUS.read_text(encoding="utf-8"))[a.prompt]["p"]
    log_dir = tempfile.mkdtemp(prefix="vaga-repeat-")
    print(f"logs: {log_dir}", flush=True)
    cfg = qc.edited_config(a.config, a.drop_arg, a.set_arg, a.env, log_dir, "repeat")
    temp0 = bench.cool_down(55, 120, 18)
    answers: list[list[dict]] = []
    status = "ok"
    try:
        srv = qc.StrataServer(cfg, 8091, log_dir)
    except RuntimeError as e:
        srv, status = None, f"start: {e}"
    if srv is not None:
        try:
            for n in range(a.times):
                try:
                    res = qc.post(srv.url + "/v1/chat/completions", {
                        "messages": [{"role": "user", "content": prompt}], "max_tokens": a.max_new, "temperature": 0,
                        "logprobs": True, "top_logprobs": 3, "chat_template_kwargs": {"enable_thinking": False}})
                    c = res["choices"][0]["logprobs"]["content"]
                except Exception as e:                          # noqa: BLE001 - recorded in the JSON line
                    status = f"request {n + 1}: {type(e).__name__}: {e}"
                    break
                answers.append([{"token": t["token"], "logprob": t["logprob"],
                                 "top": [[x["token"], x["logprob"]] for x in t["top_logprobs"]]} for t in c])
                top = [(x["token"], round(math.exp(x["logprob"]), 3)) for x in c[0]["top_logprobs"]]
                print(f"request {n + 1}: {''.join(t['token'] for t in c)!r} | first token: {top}", flush=True)
        finally:
            srv.close()
    status = status.replace(log_dir, "<log folder>")   # the JSON line holds no local paths (AGENTS.md rule 3)
    logs = "".join(p.read_text(encoding="utf-8", errors="replace") for p in pathlib.Path(log_dir).glob("*.log"))
    differ = [n + 1 for n, x in enumerate(answers) if x != answers[0]]
    first_same = bool(answers) and all(x and x[0] == answers[0][0] for x in answers)
    ok = status == "ok" and len(answers) == a.times and not differ
    if status != "ok":
        print(f"FAILED: {status}" + (f" ({PINNED})" if PINNED in logs else ""))
    elif ok:
        print("REPEATABLE: all requests give the same tokens and log probabilities")
    else:
        print(f"NOT REPEATABLE: request(s) {differ} differ from request 1; "
              f"first token {'the same' if first_same else 'different'}")
    rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "label": a.label,
           "config": pathlib.Path(a.config).name, "edits": qc.public_edits(a.drop_arg, a.set_arg, a.env),
           **bench.git_state(), "prompt": a.prompt, "times": a.times, "max_new": a.max_new,
           "gpu_temp_start_c": temp0, "status": status, PINNED.replace("-", "_"): PINNED in logs,
           "repeatable": ok, "first_token_same": first_same, "differ_from_request_1": differ, "answers": answers}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
