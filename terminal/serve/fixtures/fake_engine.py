"""A stand-in for `vagastrata --serve`: it speaks the engine's line protocol and answers with token ids from a file (serve/test_qwen4_serve_e2e.py).

Like the engine, it ends with exit code 2 at an option that it does not know. It writes its start line and each GEN line to a file, so that a test sees what the server sent.
Environment: FAKE_ENGINE_SCRIPT (a JSON file with one list of token ids for each request; the last one repeats), FAKE_ENGINE_RECORD (the file for the lines),
FAKE_ENGINE_END_IDS (the ids that end an answer), FAKE_ENGINE_DELAY (seconds between two tokens), FAKE_ENGINE_ERR_ID (a prompt with this id is answered with ERR)
and FAKE_ENGINE_NO_DRAFTER (1: a start with --draft ends with the reason in the log, like a pack that does not load).
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time

#: the options of the run config in docs/RUN.md, the draft layer, pictures and the Loop adapter: option -> number of values
OPTIONS = {"--serve": 0, "--pack": 1, "--native": 1, "--ple-gguf": 1, "--expert-profile": 1, "--expert-cache": 1, "--prefill": 1, "--max-context": 1, "--kv": 1, "--kv-resident": 1,
           "--draft": 1, "--draft-model": 1, "--draft-fallback": 1, "--draft-tap": 1, "--spec": 1, "--draft-cap": 1, "--draft-conf": 1, "--adapt-async": 1, "--adapt-swaps": 1,
           "--resident-experts": 0, "--pool-affinity": 1, "--vram-reserve-mib": 1, "--conversation-cache-mib": 1, "--mtp": 1, "--vision": 0, "--loop-adapter": 1, "--loop-passes": 1}


def say(line: str) -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def options(argv: list[str]) -> dict:
    out, i = {}, 0
    while i < len(argv):
        name = argv[i]
        if name not in OPTIONS or i + OPTIONS[name] >= len(argv):
            sys.stderr.write(f"strata generate: unknown argument {name}\n")
            sys.exit(2)
        out[name] = argv[i + 1] if OPTIONS[name] else True
        i += 1 + OPTIONS[name]
    return out


def main() -> int:
    opts = options(sys.argv[1:])
    record = open(os.environ["FAKE_ENGINE_RECORD"], "a", encoding="utf-8")
    record.write("START " + json.dumps(sys.argv[1:]) + "\n" + f"PID {os.getpid()}\n")
    record.flush()
    if os.environ.get("FAKE_ENGINE_NO_DRAFTER") == "1" and "--draft" in opts:
        sys.stderr.write("strata generate: --draft dflash2 --draft-fallback none: dflash2: cannot open the pack, so the start ends here\n")
        return 1
    scripts = json.loads(open(os.environ["FAKE_ENGINE_SCRIPT"], encoding="utf-8").read())
    end_ids = {int(x) for x in os.environ["FAKE_ENGINE_END_IDS"].split(",")}
    delay, err_id = float(os.environ.get("FAKE_ENGINE_DELAY") or 0), int(os.environ.get("FAKE_ENGINE_ERR_ID") or -1)
    ctx, passes = int(opts["--max-context"]), int(opts.get("--loop-passes", 0)) if "--loop-adapter" in opts else 0
    say(f"INFO logit_bias=1 context={ctx} kv={opts.get('--kv', 'int8')} expert_slots=2001 experts=10240 spec={opts.get('--spec', 2)}" + (f" loop_passes={passes}" if passes else "") + " engine=0.0-fake")
    say(f"READY {ctx} stop hold holdb")
    stop, cv, lines, closed = threading.Event(), threading.Condition(), [], []

    def reader() -> None:
        for line in sys.stdin:
            if line.startswith("STOP"):
                stop.set()
                continue
            with cv:
                lines.append(line)
                cv.notify()
        with cv:
            closed.append(True)
            cv.notify()

    threading.Thread(target=reader, daemon=True).start()
    done = 0
    while True:
        with cv:
            while not lines and not closed:
                cv.wait()
            if not lines:
                return 0
            line = lines.pop(0)
        if line.startswith("QUIT"):
            return 0
        if not line.startswith("GEN "):
            say(f"ERR the stand-in only knows GEN, not {line.split(' ', 1)[0].strip()}")
            continue
        stop.clear()
        record.write(line)
        record.flush()
        words = line.split()
        room, ids, keys = int(words[1]), [int(x) for x in words[-1].split(",")], dict(w.split("=", 1) for w in words[2:-1])
        if err_id in ids:
            say("ERR the stand-in refused this prompt")
            continue
        hold = [int(x) for x in keys["hold"].split(":")] if "hold" in keys else None      # hold=N:ID ends the answer after N tokens, unless ID came before
        script, done = scripts[min(done, len(scripts) - 1)], done + 1
        say(f"PP {len(ids)} {len(ids)} 1 1000.0")
        made, finish, began = [], "length", time.monotonic()
        for token in script:
            if stop.is_set() or len(made) >= room or (hold and len(made) >= hold[0] and hold[1] not in made):
                finish = "cancel" if stop.is_set() else "length" if len(made) >= room else "hold"
                break
            say(f"T {token}")
            made.append(token)
            if token in end_ids:
                finish = "stop"
                break
            time.sleep(delay)
        say(f"DONE {len(made)} {len(ids)} 1.0 {(time.monotonic() - began) * 1000:.1f} {finish} 0 0 0 0 0 0 0 0.0 {len(ids)} 0")


if __name__ == "__main__":
    sys.exit(main())
