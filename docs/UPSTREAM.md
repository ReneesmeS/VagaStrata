# Upstream

This page tells you how to follow upstream ([Niko1221/Strata](https://github.com/Niko1221/Strata)) and how to take
its useful changes. The review state and the watch list are in [research/upstream.md](../research/upstream.md).

## Rules (decision D-018)

- Do not merge upstream releases. Port the single commits that help here, with `git cherry-pick -x`.
- Port only commits that change code that we compile or run: the general engine (`engine/src`, `engine/include`,
  `engine/cmake`), the server (`terminal/serve`) and the tools that we use. Upstream's separate `.strata` engine
  (`engine/src/q4lite`, `strata-q4-lite`) is not ours: Phase B1 removed it from our tree.
- Keep the paths of the upstream files that we compile. Then later upstream commits apply to them.
- Measure each port on this laptop before you keep it (AGENTS.md rules 5 and 12). Most upstream measurements are on
  large GPUs.
- If upstream solves a problem that we solved in another way, measure both. Keep the better one, and write why.
- Record each reviewed commit in [research/upstream.md](../research/upstream.md): ported, rejected (with the reason)
  or watch.

## Set up upstream

This repository does not contain upstream's history. To review and port:

1. Add upstream: `git remote add upstream https://github.com/Niko1221/Strata.git`.
2. Fetch it without the file contents: `git fetch --filter=blob:none upstream main --tags`.
3. The digest starts at the "Reviewed up to" row of `research/upstream.md`, and `git cherry-pick -x` applies an
   upstream commit also without a common history.

## Review a release

1. Run the digest:

   ```bat
   .venv\Scripts\python.exe vaga\upstream_digest.py
   ```

   It lists what came after the "Reviewed up to" commit of [research/upstream.md](../research/upstream.md): the new
   releases, and the upstream commits in the parts that we keep, each with the files that it changes. A commit that
   we ported is marked. It also lists the open pull requests on our topics.
2. For each commit that changes code that we compile or run, decide: port, reject or watch. Write the decision and
   the reason in the review table of [research/upstream.md](../research/upstream.md).
3. Add each interesting pull request to the watch list. Add each interesting paper to
   [research/papers.md](../research/papers.md).
4. Set the "Reviewed up to" row of [research/upstream.md](../research/upstream.md) to the newest upstream commit
   that you reviewed.

## Port a commit

1. Make a branch from `main`:

   ```bat
   git switch -c port-<release>
   ```

2. Cherry-pick the commits in upstream's order. `-x` writes the upstream commit into the message:

   ```bat
   git cherry-pick -x <commit>
   ```

3. If a commit needs an earlier upstream commit, port that commit too, or adapt the change by hand.
4. Solve the conflicts:
   - A file that we removed (for example `docs/SETTINGS.md`, `terminal/setup.py`, or a file in `engine/src/q4lite` or
     `terminal/strata_cli`): remove it again with `git rm`.
   - The settings register (`terminal/data/settings-register.json`): keep our version. After the port, make it again
     from our code with `python tools/settings_register.py --no-git`. Give each new entry a status: copy it from
     upstream's register. `tools/test_settings_register.py` names each entry without a status.
   - Code: solve it by hand. Git records each solution (`rerere`), so the same conflict solves itself next time.
5. Build. Then run the checks of decision D-016: the benchmark, the yardstick if the output can change, and the
   server check for a change in the server.
6. Keep the port if it helps here and the output is correct (decision D-014). If not, delete the branch and write
   the reason in the review table.
7. Merge the branch into `main`. Update [research/upstream.md](../research/upstream.md) and the
   [changelog](../CHANGELOG.md).

## Take a pull request that upstream has not merged

1. Fetch it: `git fetch upstream pull/<number>/head:pr-<number>`.
2. Port its commits as above.
3. Record the measurement in an experiment file.
