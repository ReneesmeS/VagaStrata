#!/usr/bin/env python3
"""Measure an engine: one run per prompt length, greedy, and one JSON line per run.

Usage (from the repository folder, with the .venv Python):

    python vaga/bench.py --config <run config.json> --label <name>
           [--prompt-tokens 512,4096] [--max-new 128] [--repeat 1]
           [--drop-arg=--draft] [--set-arg=--max-context=131072] [--env STRATA_MTP_KEEP=1]
           [--exe <engine exe>] [--commit <commit of that build>] [--cooldown-c 55]
           [--out research/data/bench.jsonl]

Two engines (the "engine" key of the run config; default "strata"):
- strata: the run config that `serve.server --config` reads. Each prompt length is one one-shot engine run
  (`--tokens-file`, `--max-new`, `--greedy`). The pack tokenizer makes the prompt tokens.
- llama:  {"engine": "llama", "exe": "<llama-server.exe>", "args": [...], "port": 8099}. The script starts
  llama-server one time, makes the prompt tokens with its /tokenize, and sends one /completion for each prompt
  length (greedy, no prompt cache, exactly --max-new tokens).

The prompt is the start of vaga/bench/prompt.txt (plain prose), cut to each length.
Each result line holds the speeds, the output token IDs, the peak RAM, VRAM and GPU temperature, the mean SM clock,
the free RAM and the Windows commit limit at start, and the machine. Paths are written as file names only.
Guards: the engine is stopped if free RAM falls below --min-free-gib. Before each run, the script waits until the
GPU is at --cooldown-c or cooler (at most --cooldown-max-s), so each run starts from the same heat. It also waits
until no other program uses the CPU or the GPU, and does not start a run beside one.
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import datetime as dt
import hashlib
import json
import os
import pathlib
import platform
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import psutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROMPT = ROOT / "vaga" / "bench" / "prompt.txt"


# ---------------------------------------------------------------------------------------------- the machine

def gpu_sample() -> dict:
    """One reading of the GPU: memory in use (MiB), temperature (C), SM clock (MHz), power (W), use (%)."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu,clocks.sm,power.draw,utilization.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
        mem, temp, clock, power, use = [x.strip() for x in out.splitlines()[0].split(",")]
        num = lambda v: float(v) if v.replace(".", "", 1).isdigit() else None
        return {"mem": num(mem), "temp": num(temp), "clock": num(clock), "power": num(power), "use": num(use)}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {}


def commit_state() -> dict:
    """The Windows commit limit (RAM plus the page file) and the part of it that is still free, in GiB."""
    if os.name != "nt":
        return {}

    class MemStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MemStatus()
    m.dwLength = ctypes.sizeof(MemStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return {}
    return {"commit_limit_gib": round(m.ullTotalPageFile / 2**30, 1),
            "commit_available_gib_at_start": round(m.ullAvailPageFile / 2**30, 1)}


def machine() -> dict:
    gpu = ""
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return {"gpu": gpu, "cpu": platform.processor(), "ram_gib": round(psutil.virtual_memory().total / 2**30, 1),
            "os": f"{platform.system()} {platform.release()} {platform.version()}"}


def git_state() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "--short=9", "HEAD"), "dirty": bool(run("status", "--porcelain", "-uno"))}


class Others:
    """The CPU time and the RAM of the programs that this program did not start, from one Windows call for all processes
    (psutil cannot read the protected ones, such as the virus scanner). Windows itself is not in it: its reads and its
    memory work are mostly for the run."""

    def __init__(self):
        self.last, self.t0 = self.read(), time.time()
        self.cpu, self.ram0, self.ram_grown = collections.Counter(), self.ram(self.last), 0.0

    @staticmethod
    def read() -> dict:
        """{process id: (name, CPU seconds, private bytes in RAM)}"""
        size = ctypes.c_ulong(2**20)
        while True:
            buf = ctypes.create_string_buffer(size.value)
            if ctypes.windll.ntdll.NtQuerySystemInformation(5, buf, size, ctypes.byref(size)) == 0:     # all processes
                break
            size.value += 2**16                                                                         # (more than before)
        found, at, step = {}, 0, 1
        while step:
            step, ram, user, kernel, length, name, pid, parent = struct.unpack_from("<I4xQ24xQQH6xQ8xQQ", buf, at)
            found[pid] = (ctypes.wstring_at(name, length // 2) if name else "", (user + kernel) / 1e7, ram, parent)
            at += step

        def ours(pid):
            for _ in range(20):
                if pid == os.getpid() or pid not in found:
                    return pid in found
                pid = found[pid][3]
            return False
        return {pid: x[:3] for pid, x in found.items() if pid > 4 and x[0] != "Memory Compression" and not ours(pid)}

    @staticmethod
    def ram(now: dict) -> float:
        return sum(x[2] for x in now.values()) / 2**30

    def sample(self) -> None:
        now = self.read()
        for pid, (name, cpu, _) in now.items():
            before = self.last.get(pid, ("", 0.0))[1]
            self.cpu[name.lower().removesuffix(".exe")] += cpu - before if cpu >= before else cpu       # (less: a new process)
        self.last, self.ram_grown = now, max(self.ram_grown, self.ram(now) - self.ram0)

    def cpu_pct(self) -> tuple[float, str]:
        """The share of the CPU since the start, and the programs that used the most."""
        whole = max(time.time() - self.t0, 0.1) * psutil.cpu_count() / 100
        top = ", ".join(f"{name} {s / whole:.0f}%" for name, s in self.cpu.most_common(3) if s / whole >= 1)
        return round(sum(self.cpu.values()) / whole, 1), top


def other_work() -> str:
    """What other programs do with the machine now, "" when it is free."""
    others = Others()
    time.sleep(2)
    others.sample()
    cpu, top = others.cpu_pct()
    compilers = sorted(others.cpu.keys() & {"cicc", "cl", "clang", "clang-cl", "link", "lld-link", "rust-lld", "rustc"})
    gpu = gpu_sample().get("use") or 0
    return (f"a build runs ({', '.join(compilers)})" if compilers else f"other programs use {cpu:.0f}% of the CPU ({top})" if cpu > 8
            else f"other programs use {gpu:.0f}% of the GPU" if gpu > 25 else "")


def cool_down(limit_c: float, max_s: float, min_commit_gib: float = 0) -> float | None:
    """Wait until no other program uses the machine, the GPU is at limit_c or cooler and the free Windows commit is at
    least min_commit_gib, or max_s passed. Back-to-back engine starts can fail on the commit limit
    (pinned-memory-exhausted). Returns the GPU temperature at the start of the run; no run starts beside other work."""
    t0 = time.time()
    while True:
        work = other_work()
        temp = gpu_sample().get("temp")
        commit = commit_state().get("commit_available_gib_at_start", 1e9)
        if not work and (temp is None or temp <= limit_c) and commit >= min_commit_gib:
            return temp
        if time.time() - t0 >= max_s:
            if work:
                raise RuntimeError(f"the machine is busy: {work}. Start the run again later.")
            return temp
        time.sleep(2)


class HeldRam:
    """Locks RAM in this process until about `gib` GiB are available, as if other programs used it: a start with less free
    RAM. Windows does not write locked pages to the page file. close() gives the RAM back. Nothing happens for gib = 0."""

    def __init__(self, gib: float):
        self.at, n = None, int(psutil.virtual_memory().available - gib * 2**30) if gib else 0
        if n < 2**26:
            return
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        ptr, size = ctypes.c_void_p, ctypes.c_size_t
        for name, result, args in (("GetCurrentProcess", ptr, []), ("SetProcessWorkingSetSize", ctypes.c_int, [ptr, size, size]),
                                   ("VirtualAlloc", ptr, [ptr, size, ctypes.c_uint, ctypes.c_uint]),
                                   ("VirtualLock", ctypes.c_int, [ptr, size]), ("VirtualFree", ctypes.c_int, [ptr, size, ctypes.c_uint])):
            getattr(self.k, name).restype, getattr(self.k, name).argtypes = result, args
        me = self.k.GetCurrentProcess()
        if self.k.SetProcessWorkingSetSize(me, n + 2**28, n + 2**29):
            self.at = self.k.VirtualAlloc(None, n, 0x3000, 4)          # MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE
        if not self.at or not self.k.VirtualLock(self.at, n):
            raise OSError(f"cannot lock {n / 2**30:.1f} GiB of RAM (Windows error {ctypes.get_last_error()})")

    def close(self) -> None:
        if self.at:
            self.k.VirtualFree(self.at, 0, 0x8000)                     # MEM_RELEASE
            self.at = None


class Watch(threading.Thread):
    """Samples the process's RAM, the GPU, the free RAM and the CPU use of other programs while a run goes; stops the
    process when RAM runs short."""

    def __init__(self, proc: psutil.Process, min_free_gib: float):
        super().__init__(daemon=True)
        self.proc, self.min_free = proc, min_free_gib
        self.peak_rss = 0
        self.peak_vram = self.peak_temp = None
        self.clocks: list[float] = []
        self.min_avail = float("inf")
        self.stopped_low_ram = False
        self.others = Others()
        self.done = threading.Event()

    def run(self):
        while not self.done.is_set():
            try:
                if not self.proc.is_running():
                    return
                self.peak_rss = max(self.peak_rss, self.proc.memory_info().rss)
            except psutil.Error:
                return
            self.others.sample()
            avail = psutil.virtual_memory().available / 2**30
            self.min_avail = min(self.min_avail, avail)
            if avail < self.min_free:
                self.stopped_low_ram = True
                self.proc.kill()
                return
            g = gpu_sample()
            if g.get("mem") is not None:
                self.peak_vram = max(self.peak_vram or 0, g["mem"])
            if g.get("temp") is not None:
                self.peak_temp = max(self.peak_temp or 0, g["temp"])
            if g.get("clock"):
                self.clocks.append(g["clock"])
            time.sleep(0.5)

    def result(self, status: str = "ok") -> dict:
        """The samples, and the status of the run: "disturbed" when other programs worked beside it."""
        self.done.set()
        self.join(timeout=5)
        cpu, top = self.others.cpu_pct()
        grown = round(self.others.ram_grown, 1)
        if self.stopped_low_ram:
            status = "stopped: low RAM"
        if (cpu > 8 or grown > 0.5) and status in ("ok", "stopped: low RAM"):
            status = "disturbed"
            print(f"during this run other programs used {cpu:.0f}% of the CPU ({top}) and {grown} GiB more RAM than at its "
                  "start: it does not count", flush=True)
        return {"status": status, "other_cpu_pct": cpu, "other_ram_grown_gib": grown,
                "peak_rss_gib": round(self.peak_rss / 2**30, 2), "peak_vram_mib": self.peak_vram,
                "gpu_temp_peak_c": self.peak_temp,
                "sm_clock_mean_mhz": round(sum(self.clocks) / len(self.clocks)) if self.clocks else None,
                "ram_available_gib_min": round(self.min_avail, 1) if self.min_avail != float("inf") else None}


# ---------------------------------------------------------------------------------------------- engine: strata

def load_tokenizer(tdir: pathlib.Path):
    """The pack tokenizer, read the same way serve/server.py reads it."""
    sys.path.insert(0, str(ROOT / "terminal" / "tools"))
    import strata_tokenizer as ST
    vocab = json.loads((tdir / "vocab.json").read_text(encoding="utf-8"))
    tokens = [None] * len(vocab)
    for t, i in vocab.items():
        tokens[i] = t
    merges = (tdir / "merges.txt").read_text(encoding="utf-8").split("\n")
    types = json.loads((tdir / "token_type.json").read_text())
    tcfg = json.loads((tdir / "tokenizer.json").read_text(encoding="utf-8"))
    return ST.Tokenizer(tokens, merges, types, tcfg.get("pre") or "qwen35", tcfg.get("special_ids") or None,
                        normalizer=tcfg.get("normalizer"))


LINE_DECODE = re.compile(r"^decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s", re.M)
LINE_PREFILL = re.compile(r"^prefill\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s\s+\(time to first token ([\d.]+) ms\)", re.M)
LINE_OUTPUT = re.compile(r"^output\s*:(.*)$", re.M)
LINE_SPEC = re.compile(r"^speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+) \(([\d.]+)\), ([\d.]+) tokens per round", re.M)


class StrataEngine:
    def __init__(self, cfg, exe, args, env, log_dir, min_free, timeout):
        self.cfg, self.exe, self.args, self.env = cfg, exe, args, env
        self.log_dir, self.min_free, self.timeout = log_dir, min_free, timeout

    def version(self) -> str:
        return ""

    def tokens(self, text: str) -> list[int]:
        return load_tokenizer(pathlib.Path(self.cfg["tokenizer"])).encode(text)

    def run(self, ids: list[int], max_new: int) -> dict:
        with tempfile.NamedTemporaryFile("w", suffix=".tokens", delete=False, dir=self.log_dir) as f:
            f.write(",".join(map(str, ids)))
            tokens_file = f.name
        cmd = [self.exe, *self.args, "--tokens-file", tokens_file, "--max-new", str(max_new), "--greedy"]
        log = pathlib.Path(self.log_dir) / f"engine-{len(ids)}.log"
        with open(log, "w", encoding="utf-8", errors="replace") as err:
            proc = subprocess.Popen(cmd, cwd=self.cfg.get("cwd"), env=self.env, stdout=subprocess.PIPE, stderr=err,
                                    text=True, encoding="utf-8", errors="replace")
            watch = Watch(psutil.Process(proc.pid), self.min_free)
            watch.start()
            try:
                out, _ = proc.communicate(timeout=self.timeout)
                status = "ok" if proc.returncode == 0 else f"exit {proc.returncode}"
            except subprocess.TimeoutExpired:
                proc.kill()
                out, _ = proc.communicate()
                status = "timeout"
        rec = {**watch.result(status), "engine_log": log.name}
        if m := LINE_DECODE.search(out):
            rec.update(decode_tokens=int(m[1]), decode_tok_s=float(m[3]))
        if m := LINE_PREFILL.search(out):
            rec.update(prefill_tokens=int(m[1]), prefill_tok_s=float(m[3]), ttft_ms=float(m[4]))
        if m := LINE_SPEC.search(out):
            rec.update(spec_rounds=int(m[1]), draft_accept_rate=float(m[5]), tokens_per_round=float(m[6]))
        if m := LINE_OUTPUT.search(out):
            rec["output_ids"] = [int(x) for x in m[1].split()]
        (pathlib.Path(self.log_dir) / f"engine-{len(ids)}.out").write_text(
            LINE_OUTPUT.sub("output  : (see output_ids)", re.sub(r"^prompt\s*:.*$", "prompt  : (cut)", out, flags=re.M)),
            encoding="utf-8")
        os.unlink(tokens_file)
        return rec

    def close(self):
        pass


# ---------------------------------------------------------------------------------------------- engine: llama.cpp

class LlamaEngine:
    """llama-server, started one time for all prompt lengths of one call."""

    def __init__(self, cfg, exe, args, env, log_dir, min_free, timeout):
        self.url = f"http://127.0.0.1:{int(cfg.get('port', 8099))}"
        self.timeout, self.min_free = timeout, min_free
        self.log = open(pathlib.Path(log_dir) / "llama-server.log", "w", encoding="utf-8", errors="replace")
        self.exe = exe
        cmd = [exe, *args, "--host", "127.0.0.1", "--port", str(int(cfg.get("port", 8099)))]
        self.proc = subprocess.Popen(cmd, env=env, stdout=self.log, stderr=subprocess.STDOUT)
        self.load_watch = Watch(psutil.Process(self.proc.pid), min_free)
        self.load_watch.start()
        deadline = time.time() + timeout
        while True:
            if self.proc.poll() is not None or self.load_watch.stopped_low_ram:
                raise RuntimeError(f"llama-server stopped while it loaded (see {self.log.name})")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
                    if json.loads(r.read()).get("status") == "ok":
                        break
            except Exception:
                pass
            if time.time() > deadline:
                raise RuntimeError("llama-server did not become ready")
            time.sleep(2)
        self.load_watch.result()

    def _post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())

    def version(self) -> str:
        r = subprocess.run([self.exe, "--version"], capture_output=True, text=True, timeout=30)
        m = re.search(r"version: (\d+)", r.stdout + r.stderr)
        return f"b{m.group(1)}" if m else ""

    def tokens(self, text: str) -> list[int]:
        return self._post("/tokenize", {"content": text, "add_special": False})["tokens"]

    def run(self, ids: list[int], max_new: int) -> dict:
        watch = Watch(psutil.Process(self.proc.pid), self.min_free)
        watch.start()
        try:
            res = self._post("/completion", {"prompt": ids, "n_predict": max_new, "temperature": 0, "top_k": 1,
                                             "samplers": ["top_k"], "cache_prompt": False, "ignore_eos": True,
                                             "return_tokens": True})
            status = "ok"
        except Exception as e:                                # noqa: BLE001 - recorded, the next length still runs
            res, status = {}, f"error: {type(e).__name__}"
        rec = {**watch.result(status), "engine_log": pathlib.Path(self.log.name).name}
        t = res.get("timings") or {}
        if t:
            rec.update(decode_tokens=t.get("predicted_n"), decode_tok_s=round(t.get("predicted_per_second", 0), 2),
                       prefill_tokens=t.get("prompt_n"), prefill_tok_s=round(t.get("prompt_per_second", 0), 2),
                       ttft_ms=round(t.get("prompt_ms", 0), 1))
        if isinstance(res.get("tokens"), list):
            rec["output_ids"] = res["tokens"]
        return rec

    def close(self):
        self.proc.kill()
        self.proc.wait(timeout=30)
        self.log.close()


# ---------------------------------------------------------------------------------------------- the run

def edit_args(args: list[str], drop: list[str], sets: list[str]) -> list[str]:
    """Remove the options in `drop` (with their values) and set the `--name=value` pairs in `sets`."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        has_value = i + 1 < len(args) and not args[i + 1].startswith("--")
        if a in drop:
            i += 2 if has_value else 1
            continue
        out.append(a)
        i += 1
    for s in sets:
        name, _, value = s.partition("=")
        if name in out:
            j = out.index(name)
            if j + 1 < len(out) and not out[j + 1].startswith("--"):
                out[j + 1] = value
            else:
                out.insert(j + 1, value)
        else:
            out += [name, value] if value else [name]
    return out


#: the options whose value is a local folder: a result line has the placeholder of docs/RUN.md instead of its name
LOCAL_FOLDERS = {"--pack": "<pack>"}


def public(args: list[str]) -> list[str]:
    """The arguments for a result line: every path cut to its last part, and the pack folder as `<pack>`."""
    return [LOCAL_FOLDERS[args[i - 1]] if i and args[i - 1] in LOCAL_FOLDERS
            else pathlib.PurePath(a).name if ("\\" in a or "/" in a) else a for i, a in enumerate(args)]


def public_env(env: dict[str, str]) -> dict[str, str]:
    """The environment for a result line: a path is `<path>`, because it can hold the name of a local folder."""
    return {k: "<path>" if "\\" in v or "/" in v else v for k, v in env.items()}


def config_name(cfg: dict) -> str:
    """The run config for a result line: a placeholder with the context size, not the name of the local file."""
    args = [str(x) for x in cfg.get("args", [])]
    size = next((args[i + 1] for i in range(len(args) - 1) if args[i] in ("--max-context", "--ctx-size", "-c")), "")
    kind = "llama.cpp run config" if cfg.get("engine") == "llama" else "run config"
    return f"<{kind} {int(size) // 1024}K>" if size.isdigit() else f"<{kind}>"


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="the run config JSON")
    ap.add_argument("--label", required=True, help="a name for this build or setting, for bench_compare.py")
    ap.add_argument("--exe", help="use this engine instead of the config's exe")
    ap.add_argument("--commit", help="record this commit (when --exe is a build of another commit)")
    ap.add_argument("--prompt-tokens", default="512,4096")
    ap.add_argument("--max-new", type=int, default=128)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--drop-arg", action="append", default=[],
                    help="remove this engine option and its value; write it as --drop-arg=--name")
    ap.add_argument("--set-arg", action="append", default=[], help="set an engine option: --set-arg=--name=value")
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE for the engine's environment")
    ap.add_argument("--out", default=str(ROOT / "research" / "data" / "bench.jsonl"))
    ap.add_argument("--min-free-gib", type=float, default=1.5)
    ap.add_argument("--cooldown-c", type=float, default=55, help="wait for this GPU temperature before a run")
    ap.add_argument("--cooldown-max-s", type=float, default=180)
    ap.add_argument("--min-commit-gib", type=float, default=18,
                    help="before a run, wait until this much of the Windows commit limit is free")
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--note", default="")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    a = parse(argv)
    cfg = json.loads(pathlib.Path(a.config).read_text(encoding="utf-8"))
    kind = cfg.get("engine", "strata")
    exe = a.exe or cfg["exe"]
    args = edit_args(list(cfg.get("args", [])), a.drop_arg, a.set_arg)
    env = dict(os.environ)
    extra_env = dict(cfg.get("env") or {})
    extra_env.update(kv.split("=", 1) for kv in a.env)
    env.update(extra_env)
    env["PATH"] = os.pathsep.join([*cfg.get("lib_dirs", []), env.get("PATH", "")])
    lengths = [int(x) for x in a.prompt_tokens.split(",")]
    log_dir = tempfile.mkdtemp(prefix="vaga-bench-")
    print(f"engine logs: {log_dir}")

    avail0 = psutil.virtual_memory().available / 2**30
    commit0 = commit_state()
    Engine = {"strata": StrataEngine, "llama": LlamaEngine}[kind]
    engine = Engine(cfg, exe, args, env, log_dir, a.min_free_gib, a.timeout)
    try:
        ids = engine.tokens(PROMPT.read_text(encoding="utf-8"))
        if max(lengths) > len(ids):
            print(f"the prompt text gives only {len(ids)} tokens", file=sys.stderr)
            return 2
        version = engine.version()
        base = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "label": a.label,
                "engine": kind, **(dict(commit=a.commit, dirty=False) if a.commit else
                                   dict(commit=version, dirty=False) if kind == "llama" else git_state()),
                "exe": pathlib.Path(exe).name,
                "exe_mtime": dt.datetime.fromtimestamp(pathlib.Path(exe).stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds"),
                "config": config_name(cfg), "args": public(args), "env": public_env(extra_env), "max_new": a.max_new,
                "ram_available_gib_at_start": round(avail0, 1), **commit0, "machine": machine(), "note": a.note}
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        for n, r in ((n, r) for n in lengths for r in range(a.repeat)):
            for _ in range(3):                                    # a disturbed run does not count: do it again
                temp0 = cool_down(a.cooldown_c, a.cooldown_max_s, a.min_commit_gib)
                rec = {**base, "prompt_tokens": n, "run": r + 1, "gpu_temp_start_c": temp0, **engine.run(ids[:n], a.max_new)}
                if rec.get("output_ids"):
                    rec["output_sha1"] = hashlib.sha1(",".join(map(str, rec["output_ids"])).encode()).hexdigest()[:12]
                with open(out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"{a.label:14} {kind:6} prompt {n:6d}  write {rec.get('decode_tok_s', '-'):>7} tok/s  "
                      f"read {rec.get('prefill_tok_s', '-'):>8} tok/s  drafts {rec.get('draft_accept_rate', '-')}  "
                      f"VRAM {rec.get('peak_vram_mib')} MiB  RSS {rec.get('peak_rss_gib')} GiB  "
                      f"GPU {temp0}->{rec.get('gpu_temp_peak_c')} C {rec.get('sm_clock_mean_mhz')} MHz  "
                      f"{rec.get('output_sha1', '-')}  {rec['status']}", flush=True)
                if rec["status"] != "disturbed":
                    break
    except RuntimeError as e:
        print(f"stopped: {e}", file=sys.stderr)
        return 2
    finally:
        engine.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
