#!/usr/bin/env python3
"""List what changed upstream since the last review, and the open pull requests to watch.

Usage (from the repository folder):

    python vaga/upstream_digest.py [--days 7] [--since COMMIT] [--repo Niko1221/Strata] [--remote upstream]
                                    [--out FILE]

Needs git with the `upstream` remote, and the GitHub CLI (`gh`) for the releases and the pull requests.
The output is Markdown.
- The commits and the releases start after the "Reviewed up to" commit of research/upstream.md (decision D-018: we
  port single commits, so the merge base stays at the last merge). --since gives another start.
- Each commit names what it changes in the parts that we keep: engine, serve, control, tools (with the file names), or
  only their tests. A commit that changes only files that we removed is not listed. A commit that our history already
  holds (`git cherry-pick -x`) is marked "ported".
- A pull request that research/upstream.md already names is marked "listed".
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
#: words in a pull request title, with a weight: the model (2), our hardware (2), our limits (1)
MODEL = ["qwen4", "q4_lite", "q4lite", "q4_35b"]
HARDWARE = ["sm_120", "sm120", "blackwell", "laptop", "8 gb", "8gb", "5060", "5070", "windows", "wddm"]
LIMITS = ["expert cache", "offload", "resident", "pinned", "cpu expert", "ple", "n-gram", "mtp", "draft", "qsa",
          "kv", "router", "prefill", "decode"]
SKIP = ("[gui]", "[tui]", "[docs]", "docs:", "[split]")


def score(title: str) -> int:
    """0 to 5: 2 for the model, 2 for our hardware, 1 for one of our limits; 0 for app, docs and split work."""
    t = title.lower()
    if t.startswith(SKIP):
        return 0
    return 2 * any(w in t for w in MODEL) + 2 * any(w in t for w in HARDWARE) + any(w in t for w in LIMITS)
#: the paths whose upstream changes we take (the rest was removed)
KEPT = ["engine/src/core", "engine/src/kernels", "engine/src/prefill", "engine/src/quant", "engine/src/spec",
        "engine/src/program", "engine/src/ngram", "engine/src/platform", "engine/src/artifact",
        "engine/include", "engine/cmake", "engine/CMakeLists.txt", "terminal/serve", "terminal/tools"]
CONTROL = "terminal/strata_control/"      # of this folder, only the files that we have


def run(*cmd: str, check: bool = True) -> str:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        sys.exit(f"{' '.join(cmd)} failed:\n{r.stderr.strip()}")
    return r.stdout


def reviewed_up_to() -> str | None:
    """The commit of the row "| Reviewed up to | `<commit>` ..." in research/upstream.md, or None."""
    text = (ROOT / "research" / "upstream.md").read_text(encoding="utf-8")
    m = re.search(r"^\| Reviewed up to \| `([0-9a-f]{7,40})`", text, re.M)
    return m.group(1) if m else None


def is_test(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return name.startswith("test_") or "_test." in name or "/tests/" in path


def kept_and_removed() -> tuple[list[str], set[str]]:
    """The paths to look at, and the files in them that we removed."""
    here = set(run("git", "ls-files").splitlines())
    paths = KEPT + sorted(f for f in here if f.startswith(CONTROL))
    gone = run("git", "log", "--diff-filter=D", "--no-renames", "--format=", "--name-only", "HEAD", "--", *KEPT)
    return paths, set(gone.splitlines()) - here


def areas(files: list[str]) -> str:
    """What a commit changes in the parts that we keep: engine, serve, control, tools (with the names of up to 3 files
    or folders, else their count), or only tests."""
    tags = []
    for part, prefix, name_of in (("engine", "engine/", lambda f: f.rsplit("/", 1)[-1]),
                                  ("serve", "terminal/serve/", lambda f: f.rsplit("/", 1)[-1]),
                                  ("control", CONTROL, lambda f: f.rsplit("/", 1)[-1]),
                                  ("tools", "terminal/tools/", lambda f: f.split("/")[2])):
        hit = [f for f in files if f.startswith(prefix)]
        names = sorted({name_of(f) for f in hit if not is_test(f)})
        if names:
            tags.append(f"{part}: " + (", ".join(names) if len(names) <= 3 else f"{len(names)} files"))
        elif hit:
            tags.append(part + " tests")
    return "; ".join(tags) or "-"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=7, help="pull requests updated in this many days")
    ap.add_argument("--since", help="list the upstream commits after this one (default: the \"Reviewed up to\" "
                                    "commit of research/upstream.md, else the merge base)")
    ap.add_argument("--repo", default="Niko1221/Strata")
    ap.add_argument("--remote", default="upstream")
    ap.add_argument("--out", help="write the digest to this file instead of the screen")
    a = ap.parse_args()

    run("git", "fetch", "--quiet", a.remote, "main")
    # empty when this history has no commit in common with upstream
    merge = run("git", "merge-base", "HEAD", f"{a.remote}/main", check=False).strip()
    start = a.since or reviewed_up_to() or merge
    if not start:
        sys.exit("no start: give --since, or a \"Reviewed up to\" row in research/upstream.md")
    since = run("git", "rev-parse", "--verify", "--quiet", f"{start}^{{commit}}", check=False).strip()
    if not since:
        sys.exit(f"{start} is not a commit or a tag here: fetch it, or give --since")
    since_date = run("git", "show", "-s", "--format=%cI", since).strip()
    source = "--since" if a.since else ("research/upstream.md" if since != merge else "the merge base")
    lines = [f"# Upstream digest, {dt.date.today().isoformat()}", "",
             f"Reviewed up to: `{since[:9]}` ({since_date[:10]}, from {source}). "
             + (f"The last merge: `{merge[:9]}`." if merge else "No merge with upstream in this history."), ""]

    releases = json.loads(run("gh", "release", "list", "-R", a.repo, "-L", "15", "--json",
                              "tagName,publishedAt,name"))
    new = [r for r in releases if r["publishedAt"] > since_date]
    lines += ["## New releases", ""]
    lines += [f"- {r['tagName']} ({r['publishedAt'][:10]}): {r['name']}" for r in new] or ["- none"]

    paths, gone = kept_and_removed()
    log = run("git", "log", "--no-merges", "--name-only", "--format=%x00%H %s", f"{since}..{a.remote}/main", "--", *paths)
    commits = []
    for entry in log.split("\0")[1:]:
        head, *files = [x for x in entry.splitlines() if x]
        if files := [f for f in files if f not in gone]:
            commits.append((*head.split(" ", 1), areas(files)))
    ported = set(re.findall(r"\(cherry picked from commit ([0-9a-f]{40})\)",
                            run("git", "log", "--format=%b", f"{merge}..HEAD" if merge else "HEAD")))
    lines += ["", f"## Upstream commits in the parts we keep ({len(commits)})", ""]
    for full, subject, what in commits[:80]:
        mark = " (ported)" if full in ported else ""
        lines.append(f"- {full[:9]} [{what}]{mark} {subject}")
    if not commits:
        lines.append("- none")
    if len(commits) > 80:
        lines.append(f"- ... and {len(commits) - 80} more")

    listed = set(re.findall(r"#(\d{3,6})", (ROOT / "research" / "upstream.md").read_text(encoding="utf-8")))
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)).date().isoformat()
    prs = json.loads(run("gh", "pr", "list", "-R", a.repo, "--state", "open", "-L", "1000", "--search",
                         f"updated:>={since}", "--json", "number,title,updatedAt,author"))
    hits = sorted((p for p in prs if score(p["title"]) >= 3), key=lambda p: (-score(p["title"]), p["updatedAt"]))
    lines += ["", f"## Open pull requests on our topics, updated since {since} ({len(hits)} of {len(prs)})", "",
              "The score in brackets: 2 for Qwen4, 2 for our hardware, 1 for one of our limits.", ""]
    for p in hits:
        mark = " (listed)" if str(p["number"]) in listed else ""
        lines.append(f"- [{score(p['title'])}] #{p['number']}{mark} {p['updatedAt'][:10]} {p['author']['login']}: "
                     f"{p['title']}")
    text = "\n".join(lines) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
