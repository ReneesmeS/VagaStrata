#!/usr/bin/env python3
"""Compare the greedy answers of two engines on fixed chat prompts, and check that each difference is a near-tie.

Usage (from the repository folder, with the .venv Python):

    python vaga/quality_check.py --a <run config A> --b <run config B> --label <name>
                                  [--max-new 64] [--near 0.2] [--out research/data/quality.jsonl]
                                  [--a-drop-arg=--draft] [--a-set-arg=--prompt-cache=0] [--a-env KEY=VALUE]
                                  [--b-drop-arg=...] [--b-set-arg=...] [--b-env ...]

A run config is a VagaStrata server config (engine "strata": serve.server starts it) or a llama.cpp config
(engine "llama": llama-server starts it, with --jinja for the model's chat template). The two engines run one after
the other, never both at once. The --a-* and --b-* options change a copy of a run config, as --drop-arg, --set-arg
and --env do in vaga/bench.py; the run configs themselves do not change. A VagaStrata server stops when free RAM
falls below 1.5 GiB.

For each of 8 English prompts of tools/bench/profile_corpus.json (thinking off, temperature 0, top-5 logprobs):
- the first token where the two answers differ is found;
- at that token, each engine's gap is the probability of its own token minus that of the other engine's token
  (from its top 5; a token outside the top 5 counts as probability 0). If both gaps are below --near, the
  difference is a near-tie;
- before that token, "mean |dlogp|" is the mean difference of the two engines' log probabilities of the same tokens.
The result is PASS when every difference is a near-tie. One JSON line goes to --out.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vaga"))
import bench  # noqa: E402

CORPUS = ROOT / "tools" / "bench" / "profile_corpus.json"
PROMPTS = [18, 0, 12, 16, 22, 25, 31, 43]   # chat, code, maths, reasoning, creative, science, business, trivia


def post(url: str, body: dict, timeout: float = 900) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class StrataServer:
    def __init__(self, cfg_path: str, port: int, log_dir: str, min_free_gib: float = 1.5):
        cfg = json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8"))
        self.url = f"http://127.0.0.1:{port}"
        self.log = open(pathlib.Path(log_dir) / f"server-{port}.log", "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen([sys.executable, "-m", "serve.server", "--engine", "strata", "--config", cfg_path,
                                      "--port", str(port)], cwd=cfg.get("cwd") or str(ROOT / "terminal"),
                                     stdout=self.log, stderr=subprocess.STDOUT)
        self.stopped_low_ram = False
        threading.Thread(target=self._guard, args=(min_free_gib,), daemon=True).start()
        deadline = time.time() + 900
        while True:
            if self.proc.poll() is not None:
                self.close()
                why = "free RAM fell below the limit" if self.stopped_low_ram else "the server stopped while it started"
                raise RuntimeError(f"{why} (see {self.log.name})")
            try:
                with urllib.request.urlopen(self.url + "/v1/models", timeout=5) as r:
                    if json.loads(r.read()).get("data"):
                        return
            except Exception:
                pass
            if time.time() > deadline:
                self.close()   # do not leave a server and its engine running (AGENTS.md rule 8)
                raise RuntimeError("the server did not become ready")
            time.sleep(3)

    def _guard(self, min_free_gib: float):
        """Stop the server and its engine when free RAM falls below min_free_gib, as vaga/bench.py does."""
        import psutil
        while self.proc.poll() is None:
            if psutil.virtual_memory().available / 2**30 < min_free_gib:
                self.stopped_low_ram = True
                print(f"free RAM fell below {min_free_gib} GiB: the server stops", file=sys.stderr, flush=True)
                self._kill()
                return
            time.sleep(0.5)

    def _kill(self):
        import psutil
        try:
            root = psutil.Process(self.proc.pid)
            procs = root.children(recursive=True) + [root]
        except psutil.Error:
            return
        for p in procs:
            try:
                p.kill()
            except psutil.Error:
                pass

    def close(self):
        self._kill()
        self.log.close()


def edited_config(cfg_path: str, drop: list[str], sets: list[str], env: list[str], out_dir: str, tag: str) -> str:
    """Write a copy of a run config to out_dir with the edits of vaga/bench.py (--drop-arg, --set-arg, --env), and
    return its path. In the copy, a VagaStrata engine writes its log to out_dir, not to the log of the run config.
    The run config itself does not change (AGENTS.md rule 9)."""
    cfg = json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8"))
    cfg["args"] = bench.edit_args(list(cfg.get("args", [])), drop, sets)
    if env:
        cfg["env"] = {**(cfg.get("env") or {}), **dict(kv.split("=", 1) for kv in env)}
    if cfg.get("engine", "strata") == "strata":
        cfg["log"] = str(pathlib.Path(out_dir) / f"engine-{tag}.log")
    out = pathlib.Path(out_dir) / f"{tag}-{pathlib.Path(cfg_path).name}"
    out.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return str(out)


def public_edits(drop: list[str], sets: list[str], env: list[str]) -> dict:
    """The edits of a run config for a result line, with each path cut to its last part (the pack folder: `<pack>`)."""
    def cut(s: str) -> str:
        name, eq, value = s.partition("=")
        return name + eq + bench.LOCAL_FOLDERS.get(name, bench.public([value])[0]) if eq else s
    rec = {"drop_arg": list(drop), "set_arg": [cut(s) for s in sets], "env": [cut(e) for e in env]}
    return {k: v for k, v in rec.items() if v}


def config_name(cfg_path: str) -> str:
    """The run config at cfg_path for a result line: a placeholder, not the name of the local file."""
    return bench.config_name(json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8")))


def start(cfg_path: str, log_dir: str):
    cfg = json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8"))
    if cfg.get("engine") == "llama":
        env = {**os.environ, **(cfg.get("env") or {})}
        eng = bench.LlamaEngine(cfg, cfg["exe"], cfg["args"], env, log_dir, 1.5, 900)
        return eng, eng.url
    srv = StrataServer(cfg_path, 8091, log_dir)
    return srv, srv.url


def answers(cfg_path: str, prompts: list[str], max_new: int, log_dir: str) -> list[dict]:
    """For each prompt: {prompt_tokens, tokens: [{token, logprob, top: {token: logprob}}]}."""
    srv, url = start(cfg_path, log_dir)
    out = []
    try:
        for p in prompts:
            res = post(url + "/v1/chat/completions", {
                "messages": [{"role": "user", "content": p}], "max_tokens": max_new, "temperature": 0,
                "logprobs": True, "top_logprobs": 5, "chat_template_kwargs": {"enable_thinking": False}})
            content = ((res.get("choices") or [{}])[0].get("logprobs") or {}).get("content") or []
            out.append({"prompt_tokens": (res.get("usage") or {}).get("prompt_tokens"),
                        "tokens": [{"token": c["token"], "logprob": c["logprob"],
                                    "top": {t["token"]: t["logprob"] for t in c.get("top_logprobs", [])}}
                                   for c in content]})
    finally:
        srv.close()
    return out


def compare(ra: dict, rb: dict, near: float) -> dict:
    a, b = ra["tokens"], rb["tokens"]
    n = min(len(a), len(b))
    k = next((i for i in range(n) if a[i]["token"] != b[i]["token"]), None)
    shared = range(k if k is not None else n)
    dl = [abs(a[i]["logprob"] - b[i]["logprob"]) for i in shared]
    rec = {"prompt_tokens_a": ra["prompt_tokens"], "prompt_tokens_b": rb["prompt_tokens"],
           "same_prompt": ra["prompt_tokens"] == rb["prompt_tokens"],
           "tokens_a": len(a), "tokens_b": len(b), "same_until": k if k is not None else n,
           "mean_abs_dlogp": round(sum(dl) / len(dl), 4) if dl else None}
    if k is None:
        rec.update(diverged=False, near_tie=True)
        return rec
    ta, tb = a[k]["token"], b[k]["token"]
    prob = lambda top, t: math.exp(top[t]) if t in top else 0.0
    gap_a = prob(a[k]["top"], ta) - prob(a[k]["top"], tb)
    gap_b = prob(b[k]["top"], tb) - prob(b[k]["top"], ta)
    rec.update(diverged=True, token_a=ta, token_b=tb, gap_a=round(gap_a, 4), gap_b=round(gap_b, 4),
               near_tie=max(gap_a, gap_b) < near)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a", required=True, help="run config of engine A")
    ap.add_argument("--b", required=True, help="run config of engine B (the reference)")
    ap.add_argument("--label", required=True)
    ap.add_argument("--max-new", type=int, default=64)
    ap.add_argument("--near", type=float, default=0.2)
    ap.add_argument("--out", default=str(ROOT / "research" / "data" / "quality.jsonl"))
    for side in ("a", "b"):
        ap.add_argument(f"--{side}-drop-arg", action="append", default=[],
                        help=f"remove this option of engine {side.upper()} and its value: --{side}-drop-arg=--name")
        ap.add_argument(f"--{side}-set-arg", action="append", default=[],
                        help=f"set an option of engine {side.upper()}: --{side}-set-arg=--name=value")
        ap.add_argument(f"--{side}-env", action="append", default=[],
                        help=f"KEY=VALUE for the environment of engine {side.upper()}")
    a = ap.parse_args()
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    prompts = [corpus[i]["p"] for i in PROMPTS]
    import tempfile
    log_dir = tempfile.mkdtemp(prefix="vaga-quality-")
    print(f"logs: {log_dir}", flush=True)
    cfg_a = edited_config(a.a, a.a_drop_arg, a.a_set_arg, a.a_env, log_dir, "a")
    cfg_b = edited_config(a.b, a.b_drop_arg, a.b_set_arg, a.b_env, log_dir, "b")
    ans_a = answers(cfg_a, prompts, a.max_new, log_dir)
    bench.cool_down(55, 120, 18)
    ans_b = answers(cfg_b, prompts, a.max_new, log_dir)
    rows = [compare(x, y, a.near) for x, y in zip(ans_a, ans_b)]
    print(f"| Prompt | Prompt tokens A / B | Same tokens | Mean abs dlogp | First difference (A / B) | Gap A | Gap B | Near-tie |")
    print("|---|---|---:|---:|---|---:|---:|---|")
    for i, r in zip(PROMPTS, rows):
        diff = f"{r.get('token_a')!r} / {r.get('token_b')!r}" if r["diverged"] else "none"
        print(f"| {corpus[i]['d']} | {r['prompt_tokens_a']} / {r['prompt_tokens_b']} "
              f"| {r['same_until']} of {min(r['tokens_a'], r['tokens_b'])} | {r['mean_abs_dlogp']} "
              f"| {diff} | {r.get('gap_a', '-')} | {r.get('gap_b', '-')} | {'yes' if r['near_tie'] else 'NO'} |")
    valid = [r for r in rows if r["same_prompt"]]
    ok = bool(valid) and all(r["near_tie"] for r in valid)
    if len(valid) < len(rows):
        print(f"{len(rows) - len(valid)} prompt(s) have different prompt token counts: the two servers render the chat "
              f"template differently, so those rows do not count")
    print("PASS" if ok else "FAIL: a difference is not a near-tie; look for a fault")
    rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "label": a.label,
           "a": config_name(a.a), "b": config_name(a.b),
           "a_edits": public_edits(a.a_drop_arg, a.a_set_arg, a.a_env),
           "b_edits": public_edits(a.b_drop_arg, a.b_set_arg, a.b_env), **bench.git_state(), "max_new": a.max_new,
           "near": a.near, "prompts": PROMPTS, "rows": rows, "pass": ok}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
