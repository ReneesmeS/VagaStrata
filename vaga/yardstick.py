#!/usr/bin/env python3
"""Run upstream's quant quality yardstick (terminal/tools/quant_quality.py) on this machine.

Usage (from the repository folder, with the .venv Python):

    python vaga/yardstick.py run --config <run config> --out <RUN.tsv> [--drop-arg=--draft]
           [--set-arg=--resident-budget-gib=14] [--set-arg=--kv=int8] [--env KEY=VALUE] [--gpu-experts [N]]
    python vaga/yardstick.py compare <REF.tsv> <RUN.tsv> [...] [--segments] [--json FILE]
    python vaga/yardstick.py prompt --config <run config> --out <folder> [the same options as run]
    python vaga/yardstick.py pcompare <reference folder> <folder> [...]

`prompt` checks the batched prompt path instead: 20 prompts (the first 256, 512, 768 and 1,000 tokens of each text),
and the whole next-token distribution after each. `pcompare` gives the KL over the whole vocabulary and the top-1
agreement against a reference folder.

The yardstick reads 5 texts of 1,000 tokens (code, docs, English, other languages, an agent transcript) through the
decode windows. For each position, it records the log probability of the next token of the text and the 64 most
likely tokens. `compare` gives the top-1 agreement and the KL divergence against a reference run, the perplexity
of the text in each run, and the paired test of decision D-014: the perplexity change with its 95% range and t
(|t| above 2 is significant). The yardstick fixes the experts on the CPU, no expert adaptation, no prompt-lookup drafts,
no prompt cache and an fp16 KV cache, so each run is repeatable.

This wrapper adds three things to the upstream tool, which stays unchanged:
- --drop-arg and --set-arg change a copy of the run config, as in vaga/bench.py.
- A --set-arg that names a fixed option of the yardstick changes that option (for example --set-arg=--kv=int8).
- The folders of the config's lib_dirs go on PATH, so that the engine finds the CUDA libraries on Windows.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vaga"))
sys.path.insert(0, str(ROOT / "terminal" / "tools"))
import bench  # noqa: E402
import quality_check as qc  # noqa: E402
import quant_quality as qq  # noqa: E402


def paired(ref_path: str, run_paths: list[str]) -> None:
    """The paired test of decision D-014: the change of the log loss per token, run minus reference, with its 95%
    range and t = mean / standard error. |t| above 2 is a significant change of the perplexity."""
    import math
    ref = qq.read_run(ref_path)
    print("paired test: perplexity change against the reference (95% range), t")
    for path in run_paths:
        run = qq.read_run(path)
        d = [ref[s][p][1] - run[s][p][1] for s in ref for p in ref[s] if p in run.get(s, {})]
        if len(d) < 2:
            continue
        m = sum(d) / len(d)
        se = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1) / len(d))
        pct = lambda v: 100 * (math.exp(v) - 1)
        print(f"{pathlib.Path(path).name[:40]:40s} {pct(m):+6.2f}% ({pct(m - 2 * se):+.2f}% to {pct(m + 2 * se):+.2f}%), "
              f"t {m / se if se else 0.0:+.1f}")


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["compare"]:
        sys.argv = [qq.__file__, *argv]
        rc = qq.main()
        files, skip = [], False
        for x in argv[1:]:
            if skip or x == "--segments":
                skip = False
                continue
            if x == "--json":
                skip = True
                continue
            files.append(x)
        paired(files[0], files[1:])
        return rc
    if argv[:1] not in (["run"], ["prompt"]):
        sys.argv = [qq.__file__, *argv]
        return qq.main()
    cmd = argv[0]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--drop-arg", action="append", default=[], help="remove a config option: --drop-arg=--name")
    ap.add_argument("--set-arg", action="append", default=[],
                    help="set a config option or a fixed option of the yardstick: --set-arg=--name=value")
    a, rest = ap.parse_known_args(argv[1:])
    fixed_names = set(qq.FIXED[::2])
    fixed_sets = [s for s in a.set_arg if s.partition("=")[0] in fixed_names]
    qq.FIXED = bench.edit_args(list(qq.FIXED), [], fixed_sets)
    cfg_path = qc.edited_config(a.config, a.drop_arg, [s for s in a.set_arg if s not in fixed_sets], [],
                                tempfile.mkdtemp(prefix="vaga-yardstick-"), "yardstick")
    cfg = json.loads(pathlib.Path(cfg_path).read_text(encoding="utf-8"))
    os.environ["PATH"] = os.pathsep.join([*cfg.get("lib_dirs", []), os.environ.get("PATH", "")])
    print(f"fixed options: {' '.join(qq.FIXED)}", flush=True)
    sys.argv = [qq.__file__, cmd, "--config", cfg_path, *rest]
    return qq.main()


if __name__ == "__main__":
    sys.exit(main())
