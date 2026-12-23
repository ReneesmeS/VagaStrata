#!/usr/bin/env python3
"""Compare two setups on a warm server: sessions in a balanced order, several requests in each session, and the
95% range of the change.

Usage (from the repository folder, with the .venv Python; write the paths with "/"):

    python vaga/bench_warm.py --a "<options of A>" --b "<options of B>" [--sessions 3] [--warmup 2]
                               [--requests 6] [--prompt-tokens 4096] [--max-new 128] [--note TEXT]
    python vaga/bench_warm.py --compare <label A> <label B>

The options of a setup are those of vaga/bench.py: --config <run config> --label <name> [--exe <engine exe>]
[--commit <commit of that build>] [--drop-arg=--name] [--set-arg=--name=value] [--env KEY=VALUE].

A session starts the server (serve.server) from a copy of the run config, sends --warmup requests that do not count,
then --requests measured requests, and stops the server. The sessions run in the order A, B, B, A, A, B (--sessions
of each setup). Each request is a chat request with thinking off and temperature 0: the start of
vaga/bench/prompt.txt, cut to --prompt-tokens, with its own number in front (the server cannot reuse the previous
prompt), and the request to continue the text. The speeds come from the engine's own clock (the response's
`timings`): read = prompt_per_second, write = predicted_per_second.

--mixed: each request has a text of another kind (prose, C++, docs, Python, JSON, CUDA) and another task. The same
text again and again hides the work of the caches: they hold its experts after the first request. The texts are files
of this repository, so compare only sessions of one run. --free-start-gib N: the script holds RAM so that N GiB are
free before each session.

The comparison takes the mean of the measured requests of each session. The requests of one session are not
independent (the expert cache and the draft costs adapt), so the session is the unit: the change of B against A is
the change of the mean of the session means, in percent of A's, with its 95% range (Welch's t over the sessions).

Guards, as in vaga/bench.py: the server stops when free RAM falls below --min-free-gib. Before each session, the
script waits until the GPU is at --cooldown-c or cooler and --min-commit-gib of the Windows commit limit is free.
Each measured request is one JSON line in research/data/bench_warm.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import shlex
import statistics
import sys
import tempfile
import time
import urllib.request

import psutil

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bench           # noqa: E402
import bench_compare   # noqa: E402
import quality_check   # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "research" / "data" / "bench_warm.jsonl"
PORT = 8092
#: --mixed: the file, its first line, and the request after the text
MIXED = [("vaga/bench/prompt.txt", 0, "Continue this text. Write at least 500 more words."),
         ("engine/src/core/expert_source.cpp", 5200, "Explain in detail, function by function, what this C++ code does."),
         ("docs/DECISIONS.md", 60, "Write a critical review of these decisions, one paragraph for each decision."),
         ("terminal/serve/server.py", 6000, "Write unit tests in Python for the functions in this code."),
         ("terminal/data/settings-register.json", 400, "Write a Python script that reads this JSON, checks it, and prints a table."),
         ("engine/src/kernels/cuda/dflash2.cu", 0, "Find possible bugs in this CUDA code and explain each one in detail.")]


def setup_options(text: str) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="setup", add_help=False)
    ap.add_argument("--config", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--exe")
    ap.add_argument("--commit")
    ap.add_argument("--drop-arg", action="append", default=[])
    ap.add_argument("--set-arg", action="append", default=[])
    ap.add_argument("--env", action="append", default=[])
    return ap.parse_args(shlex.split(text))


def prompts(cfg: dict, n_tokens: int, count: int, mixed: bool) -> list[str]:
    """count prompts, each with its own number: the start of the benchmark text (mixed: of the texts of MIXED, in turn),
    cut to n_tokens pack tokens, and a request."""
    tok = bench.load_tokenizer(pathlib.Path(cfg["tokenizer"]))
    out = []
    for k in range(count):
        path, line, ask = MIXED[k % len(MIXED)] if mixed else (bench.PROMPT, 0, "Continue this text. Write at least 400 more words.")
        text = "".join((ROOT / path).read_text(encoding="utf-8").splitlines(keepends=True)[line:])
        ids = tok.encode(text[:24 * n_tokens])
        if n_tokens > len(ids):
            sys.exit(f"{path} gives only {len(ids)} tokens")
        out.append(f"Text {k + 1}.\n\n{tok.decode(ids[:n_tokens])}\n\n{ask}")
    return out


def chat(url: str, text: str, max_new: int, timeout: float) -> dict:
    body = {"messages": [{"role": "user", "content": text}], "max_tokens": max_new, "temperature": 0,
            "stream": False, "chat_template_kwargs": {"reasoning_effort": "off"}}
    req = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def session(spec: argparse.Namespace, which: str, number: int, a: argparse.Namespace, texts: list[str],
            base: dict, log_root: pathlib.Path) -> str:
    """One server start, the warm-up requests and the measured requests, written to the data file. Returns the status."""
    sdir = pathlib.Path(tempfile.mkdtemp(prefix=f"s{number}-{which}-", dir=log_root))
    cfg_path = quality_check.edited_config(spec.config, spec.drop_arg, spec.set_arg, spec.env, str(sdir), which)
    cfg = json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8"))
    if spec.exe:
        cfg["exe"] = spec.exe
        pathlib.Path(cfg_path).write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    temp0 = bench.cool_down(a.cooldown_c, a.cooldown_max_s, a.min_commit_gib)
    t_wait = time.time()
    while psutil.virtual_memory().available / 2**30 < a.min_free_start_gib and time.time() - t_wait < a.cooldown_max_s:
        time.sleep(2)
    held = bench.HeldRam(a.free_start_gib)
    avail0, commit0 = psutil.virtual_memory().available / 2**30, bench.commit_state()
    if avail0 < a.min_free_start_gib:
        raise RuntimeError(f"free RAM is {avail0:.1f} GiB; a session starts with {a.min_free_start_gib} GiB or more "
                           f"(--min-free-start-gib). Close large programs, then start again.")
    t0 = time.time()
    srv = quality_check.StrataServer(cfg_path, PORT, str(sdir), a.min_free_gib)
    start_s = time.time() - t0
    watch = bench.Watch(psutil.Process(srv.proc.pid), 0.0)     # samples only: the server's own guard stops it
    watch.start()
    rows, status = [], "ok"
    try:
        for k, text in enumerate(texts):
            try:
                res = chat(srv.url, text, a.max_new, a.timeout)
            except Exception as e:                                # noqa: BLE001 - recorded, the session ends
                status = "stopped: low RAM" if srv.stopped_low_ram else f"error: {type(e).__name__}"
                break
            t, choice = res.get("timings") or {}, (res.get("choices") or [{}])[0]
            rec = {"request": k + 1 - a.warmup, "cache_n": t.get("cache_n"), "prompt_n": t.get("prompt_n"),
                   "prefill_tok_s": t.get("prompt_per_second"), "decode_tokens": t.get("predicted_n"),
                   "decode_tok_s": t.get("predicted_per_second"), "draft_n": t.get("draft_n"),
                   "draft_n_accepted": t.get("draft_n_accepted"), "finish": choice.get("finish_reason")}
            if rec["draft_n"]:
                rec["draft_accept_rate"] = round(rec["draft_n_accepted"] / rec["draft_n"], 3)
            kind = "warm-up" if k < a.warmup else f"request {rec['request']}"
            print(f"  {spec.label:16} session {number} {kind:10}  read {rec['prefill_tok_s']} tok/s  "
                  f"write {rec['decode_tok_s']} tok/s  ({rec['prompt_n']} read, {rec['decode_tokens']} written, "
                  f"drafts {rec.get('draft_accept_rate', '-')}, {rec['finish']})", flush=True)
            if k >= a.warmup:
                rows.append(rec)
    finally:
        srv.close()
        w = watch.result(status)
        status = w["status"]
        held.close()
    sess = {"session": number, "setup": which.upper(), "server_start_s": round(start_s, 1),
            "gpu_temp_start_c": temp0, "gpu_temp_peak_c": w["gpu_temp_peak_c"],
            "sm_clock_mean_mhz": w["sm_clock_mean_mhz"], "ram_available_gib_at_start": round(avail0, 1),
            "ram_available_gib_min": w["ram_available_gib_min"], "other_cpu_pct": w["other_cpu_pct"],
            "other_ram_grown_gib": w["other_ram_grown_gib"], **commit0}
    lines = [{**base, **setup_record(spec, cfg), **sess, **r, "status": status} for r in rows]
    with open(a.out, "a", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line) + "\n")
    if status not in ("ok", "disturbed"):
        raise RuntimeError(f"session {number} ({spec.label}): {status} (logs: {sdir})")
    return status


def setup_record(spec: argparse.Namespace, cfg: dict) -> dict:
    exe = pathlib.Path(cfg["exe"])
    args = bench.edit_args(list(cfg.get("args", [])), [], [])
    return {"label": spec.label, "engine": "strata",
            **(dict(commit=spec.commit, dirty=False) if spec.commit else bench.git_state()),
            "exe": exe.name, "exe_mtime": dt.datetime.fromtimestamp(exe.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds"),
            "config": bench.config_name(cfg), "args": bench.public(args), "env": bench.public_env(cfg.get("env") or {})}


def compare(path: pathlib.Path, la: str, lb: str) -> int:
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    rows = [r for r in rows if r.get("status") == "ok" and r["label"] in (la, lb)]
    sessions: dict[tuple, list[dict]] = {}
    for r in rows:
        sessions.setdefault((r["label"], r["run_id"], r["session"]), []).append(r)
    stats = {}
    for label in (la, lb):
        groups = [g for (lab, _, _), g in sessions.items() if lab == label]
        if len(groups) < 2:
            print(f"{label}: fewer than 2 sessions", file=sys.stderr)
            return 1
        vals = lambda g, k: [x[k] for x in g if x.get(k) is not None]
        mean = lambda g, k: statistics.mean(vals(g, k))
        cv = lambda g, k: statistics.stdev(vals(g, k)) / mean(g, k) * 100 if len(vals(g, k)) > 1 else 0.0
        stats[label] = {"write": [mean(g, "decode_tok_s") for g in groups],
                        "read": [mean(g, "prefill_tok_s") for g in groups],
                        "drafts": statistics.mean(x.get("draft_accept_rate") or 0 for g in groups for x in g),
                        "cv_write": statistics.mean(cv(g, "decode_tok_s") for g in groups),
                        "cv_read": statistics.mean(cv(g, "prefill_tok_s") for g in groups),
                        "requests": sum(len(g) for g in groups),
                        "short": sum(1 for g in groups for x in g if x.get("finish") != "length"),
                        "prompt": rows[0]["prompt_tokens"], "sessions": len(groups)}
    print(f"| Label | Sessions | Requests | Write (tok/s) | Read (tok/s) | Drafts accepted "
          f"| Spread in a session (write / read) | Short answers |")
    print("|---|---:|---:|---:|---:|---:|---|---:|")
    for label in (la, lb):
        s = stats[label]
        sd = lambda v: statistics.stdev(v) if len(v) > 1 else 0.0
        print(f"| {label} | {s['sessions']} | {s['requests']} | {statistics.mean(s['write']):.1f} "
              f"(sd {sd(s['write']):.1f}) | {statistics.mean(s['read']):.0f} (sd {sd(s['read']):.0f}) "
              f"| {s['drafts'] * 100:.0f}% | {s['cv_write']:.1f}% / {s['cv_read']:.1f}% | {s['short']} |")
    w = bench_compare.welch(stats[la]["write"], stats[lb]["write"])
    r = bench_compare.welch(stats[la]["read"], stats[lb]["read"])
    print(f"\n{lb} against {la} (session means, {stats[la]['prompt']}-token prompts): "
          f"write {w[0]:+.1f}% (95% range {bench_compare.welch_text(w)}), "
          f"read {r[0]:+.1f}% (95% range {bench_compare.welch_text(r)})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", help="the options of setup A, in one string")
    ap.add_argument("--b", help="the options of setup B, in one string")
    ap.add_argument("--compare", nargs=2, metavar=("LABEL_A", "LABEL_B"), help="only print the comparison")
    ap.add_argument("--sessions", type=int, default=3, help="sessions of each setup")
    ap.add_argument("--warmup", type=int, default=2, help="requests at the start of a session that do not count")
    ap.add_argument("--requests", type=int, default=6, help="measured requests in each session")
    ap.add_argument("--prompt-tokens", type=int, default=4096)
    ap.add_argument("--max-new", type=int, default=128)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--min-free-gib", type=float, default=1.5)
    ap.add_argument("--cooldown-c", type=float, default=55)
    ap.add_argument("--cooldown-max-s", type=float, default=180)
    ap.add_argument("--min-commit-gib", type=float, default=18)
    ap.add_argument("--min-free-start-gib", type=float, default=24,
                    help="free RAM before each session: a prompt reads the experts outside the RAM copy through the "
                         "mapped model file, and free RAM falls by about their size; with the K/V in RAM the lowest "
                         "free RAM was 21.2 to 21.5 GiB below that at the start (EXP-0019)")
    ap.add_argument("--free-start-gib", type=float, default=0, help="hold RAM so that this much is free before each session")
    ap.add_argument("--mixed", action="store_true", help="a text of another kind in each request")
    ap.add_argument("--timeout", type=float, default=600, help="seconds for one request")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.compare:
        return compare(pathlib.Path(a.out), *a.compare)
    if a.free_start_gib:
        a.min_free_start_gib = min(a.min_free_start_gib, a.free_start_gib - 0.5)
    if not (a.a and a.b):
        ap.error("give --a and --b, or --compare")
    specs = {"a": setup_options(a.a), "b": setup_options(a.b)}
    if specs["a"].label == specs["b"].label:
        ap.error("give A and B their own labels")
    for which, spec in specs.items():
        if not any(s.startswith("--resident-budget-gib=") for s in spec.set_arg):
            print(f"note: setup {which.upper()} has no --set-arg=--resident-budget-gib=N: its RAM copy then depends on "
                  f"the free RAM, and the copy's size changes the write speed much (EXP-0017)", flush=True)
    cfg_a = json.loads(pathlib.Path(specs["a"].config).read_text(encoding="utf-8"))
    texts = prompts(cfg_a, a.prompt_tokens, a.warmup + a.requests, a.mixed)
    order = (["a", "b", "b", "a"] * a.sessions)[:2 * a.sessions]
    log_root = pathlib.Path(tempfile.mkdtemp(prefix="vaga-warm-"))
    run_id = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    base = {"time": run_id, "run_id": run_id, "mode": "warm", "prompt_tokens": a.prompt_tokens, "max_new": a.max_new,
            "warmup": a.warmup, "mixed": a.mixed, "free_start_gib": a.free_start_gib or None, "machine": bench.machine(), "note": a.note}
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    print(f"order: {' '.join(x.upper() for x in order)}; logs: {log_root}", flush=True)
    for number, which in enumerate(order, 1):
        print(f"--- session {number} of {len(order)}: {which.upper()} ({specs[which].label})", flush=True)
        try:                                                      # a disturbed session does not count: do it again
            if all(session(specs[which], which, number, a, texts, base, log_root) == "disturbed" for _ in range(3)):
                raise RuntimeError("the machine is busy. Start the benchmark again later.")
        except RuntimeError as e:
            print(f"stopped: {e}", file=sys.stderr)
            return 2
    return compare(pathlib.Path(a.out), specs["a"].label, specs["b"].label)


if __name__ == "__main__":
    sys.exit(main())
