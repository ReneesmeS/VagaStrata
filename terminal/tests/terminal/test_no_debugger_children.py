"""The product never starts a debugger on a user's machine (strata_control/childenv.py).

ggml's abort path forks `gdb --batch -ex attach <pid>` (Linux; lldb and backtrace_symbols after it).  Every child Strata starts therefore gets
GGML_NO_BACKTRACE=1, unless a developer sets STRATA_BACKTRACE=1.  These tests check the helper, the environment of every spawn site that builds one, and
list every place product code starts a process, so a new one has to be looked at (does it start a Strata program? then it needs the variable).

    python -m pytest tests/terminal/test_no_debugger_children.py
"""
import ast
import os
import unittest
from pathlib import Path
from unittest import mock

from strata_control.childenv import DEVELOPER_SWITCH, NO_BACKTRACE, quiet_crash_env

ROOT = Path(__file__).resolve().parents[2]


class Helper(unittest.TestCase):
    def test_sets_the_variable(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(quiet_crash_env({})[NO_BACKTRACE], "1")

    def test_without_an_argument_it_changes_this_process(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            quiet_crash_env()
            self.assertEqual(os.environ[NO_BACKTRACE], "1")

    def test_a_value_that_is_already_there_is_kept(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(quiet_crash_env({NO_BACKTRACE: "0"})[NO_BACKTRACE], "0")      # ggml reads any value as "skip"

    def test_the_developer_switch_leaves_the_backtrace_on(self):
        for how in ("1", "yes", "true", "anything"):
            with self.subTest(how=how), mock.patch.dict(os.environ, {DEVELOPER_SWITCH: how}, clear=True):
                self.assertNotIn(NO_BACKTRACE, quiet_crash_env(dict(os.environ)))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertNotIn(NO_BACKTRACE, quiet_crash_env({DEVELOPER_SWITCH: "1"}))       # named in the dict being built, not in this process

    def test_the_switch_set_to_nothing_or_zero_is_not_a_request(self):
        for how in ("", "0", "no", "off", "False"):
            with self.subTest(how=how), mock.patch.dict(os.environ, {DEVELOPER_SWITCH: how}, clear=True):
                self.assertEqual(quiet_crash_env(dict(os.environ))[NO_BACKTRACE], "1")

    def test_it_returns_the_dict_it_was_given(self):
        env = {"A": "1"}
        self.assertIs(quiet_crash_env(env), env)


class SpawnEnvironments(unittest.TestCase):
    """The environment each site that builds one hands to its child."""

    def setUp(self):
        patcher = mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k not in (NO_BACKTRACE, DEVELOPER_SWITCH)}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_engine_and_the_picture_reader(self):
        import serve.server as server
        env = server.child_env({})
        self.assertEqual(env[NO_BACKTRACE], "1")
        self.assertEqual(server.vision_env({}, env)[NO_BACKTRACE], "1")
        self.assertEqual(server.vision_env({"vision": {"cuda_device": 1}}, env)[NO_BACKTRACE], "1")     # the copy for a reader on its own card
        self.assertEqual(server.child_env({}, offline=True)[NO_BACKTRACE], "1")

    def test_the_vision_section_env_reaches_the_reader_alone(self):
        import serve.server as server
        cfg = {"env": {"STRATA_X": "engine"}, "vision": {"env": {"GPU_MAX_HW_QUEUES": 1, "STRATA_X": "reader"}}}
        env = server.child_env(cfg)
        reader = server.vision_env(cfg, env)
        self.assertEqual(reader["GPU_MAX_HW_QUEUES"], "1")          # numbers become strings, as the top-level env's
        self.assertEqual(reader["STRATA_X"], "reader")              # the section's value wins for the reader
        self.assertNotIn("GPU_MAX_HW_QUEUES", env)                  # and the engine's environment is untouched
        self.assertEqual(env["STRATA_X"], "engine")
        self.assertEqual(reader[NO_BACKTRACE], "1")
        both = {"backend": "hip", "vision": {"cuda_device": 1, "env": {"GPU_MAX_HW_QUEUES": "1"}}}
        reader = server.vision_env(both, server.child_env(both))
        self.assertEqual((reader["HIP_VISIBLE_DEVICES"], reader["GPU_MAX_HW_QUEUES"]), ("1", "1"))
        self.assertIs(server.vision_env({"vision": {}}, env), env)  # no section env, no card: the engine's mapping, unchanged

    def test_the_developer_switch_reaches_the_engine_environment(self):
        import serve.server as server
        with mock.patch.dict(os.environ, {DEVELOPER_SWITCH: "1"}):
            env = server.child_env({})
        self.assertNotIn(NO_BACKTRACE, env)

    def test_the_config_may_name_it_itself(self):
        import serve.server as server
        self.assertEqual(server.child_env({"env": {NO_BACKTRACE: "0"}})[NO_BACKTRACE], "0")

    def test_sd_cli(self):
        from serve import images
        self.assertEqual(images.image_env({})[NO_BACKTRACE], "1")
        self.assertEqual(images.image_env({}, base={"PATH": "x"})[NO_BACKTRACE], "1")


class EntryPointsSetItForEveryChild(unittest.TestCase):
    """Programs started without an environment of their own inherit this process's: the server sets it there."""

    def test_the_server_calls_the_helper(self):
        text = (ROOT / "serve/server.py").read_text(encoding="utf-8")
        self.assertIn("quiet_crash_env()", text[text.index("\ndef main("):][:6000])


# Every place product code starts a process, with what it starts.  A file may hold at most this many; a new site fails the test until it is
# listed here (and, when it starts a Strata program - the engine, the picture reader, sd-cli - it builds its environment with quiet_crash_env or
# inherits the one that the server set).
STRATA_PROGRAMS = {
    "serve/server.py": 6,              # the engine, the picture reader (env from child_env / vision_env), the strata-device probe, before_load commands, --export-tokenizer (quiet_crash_env)
    "serve/server_parts/engines.py": 2,   # (moved out of serve/server.py unchanged, file split)
    "serve/images.py": 1,              # sd-cli (image_env)
    "serve/lifeline.py": 4,            # the wrapper every child goes through (ps, a watcher); no program of ours of its own
    "serve/winjob.py": 2,              # lifeline.popen's Windows start inside the job (suspended, then resumed) + the plain Popen off Windows: the caller's env as given
}
OTHER_PROGRAMS = {
    "serve/oomd_pacer.py": 1,            # systemctl (read-only: is systemd-oomd active, its limit)
    "serve/mcp.py": 2,                 # the person's MCP servers and taskkill
    "serve/telemetry.py": 3,           # sysctl, a Metal tool, PowerShell's Get-PnpDevice (the Windows AMD PCIe link, #4884)
    "strata_control/gpu_roles.py": 1,          # python -c
    "strata_control/procs.py": 3,              # ps, taskkill
}

_SUBPROCESS = {"Popen", "run", "call", "check_output", "check_call"}
_OS = {"execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe", "spawnv", "spawnve", "spawnvp", "spawnl", "spawnle", "system", "startfile"}


def _is_spawn(node) -> bool:
    f = node.func
    if isinstance(f, ast.Attribute):
        name = f.value.id if isinstance(f.value, ast.Name) else ""
        return (name == "subprocess" and f.attr in _SUBPROCESS) or (name == "os" and f.attr in _OS) or (f.attr == "popen" and name in ("lifeline", "_lifeline"))
    return isinstance(f, ast.Name) and f.id in ("popen", "Popen", "_popen", "execv", "execve")


def spawn_sites() -> dict:
    files = sorted(p for d in ("serve", "strata_control") for p in (ROOT / d).rglob("*.py"))
    out = {}
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        if p.name.startswith("test_") or "/tests/" in rel or not p.is_file():
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        n = sum(1 for node in ast.walk(tree) if isinstance(node, ast.Call) and _is_spawn(node))
        if n:
            out[rel] = n
    return out


class EverySpawnSiteIsListed(unittest.TestCase):
    def test_no_process_is_started_that_nobody_has_looked_at(self):
        known = {**STRATA_PROGRAMS, **OTHER_PROGRAMS}
        new = {rel: n for rel, n in spawn_sites().items() if n > known.get(rel, 0)}
        self.assertEqual(new, {}, "a new place that starts a process: if it starts a Strata program (engine, picture reader, sd-cli) "
                                  "its environment must carry GGML_NO_BACKTRACE (strata_control.childenv.quiet_crash_env); then list it in "
                                  "STRATA_PROGRAMS (or OTHER_PROGRAMS when it starts nothing of ours) in tests/terminal/test_no_debugger_children.py")

    def test_the_two_lists_do_not_overlap(self):
        self.assertEqual(set(STRATA_PROGRAMS) & set(OTHER_PROGRAMS), set())


if __name__ == "__main__":
    unittest.main()
