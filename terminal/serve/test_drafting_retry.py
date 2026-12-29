"""A start with DFlash2 that ends before the engine is ready runs once more without a drafter, and one line says so (serve/server.py nodraft_retry_args).
A real process and a real pipe (a fake engine program), like serve/test_fatal_recovery.py."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from serve import server
from serve.server import EngineDied, StrataEngine, nodraft_retry_args

FAKE = r'''
import sys
from pathlib import Path
args = sys.argv[1:]
Path(args[args.index('--starts') + 1]).open('a').write(' '.join(args) + '\n')
if '--draft' in args and '--die-on-draft' in args:
    sys.stderr.write('strata generate: --draft dflash2 drafts without the MTP layer and needs --draft-model PACK, --spec 2 or more and --mtp DIR (for DIR/draft_vocab.bin)\n')
    sys.stderr.flush()
    raise SystemExit(2)
if '--die-short' in args and ('--draft' in args or '--mtp' in args):
    sys.stderr.write('ggml_cuda_init: failed to initialize CUDA: no CUDA-capable device is detected'+chr(10))
    sys.stderr.write('strata generate: layer split, CUDA1 expert cache: no room'+chr(10))
    sys.stderr.flush()
    raise SystemExit(1)
if '--die-once' in args and not Path(args[args.index('--die-once') + 1]).exists():
    Path(args[args.index('--die-once') + 1]).touch()
    raise SystemExit(3)
if '--die-always' in args:
    sys.stderr.write('strata generate: something else is wrong\n')
    sys.stderr.flush()
    raise SystemExit(2)
print('READY 4096 stop', flush=True)
for line in sys.stdin:
    if line.startswith('QUIT'):
        break
'''


class RetriesWithoutTheDrafter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        py = self.root / "native.py"
        if os.name == "nt":
            py.write_text(FAKE)
            self.script = self.root / "native.cmd"
            self.script.write_text(f'@"{sys.executable}" "{py}" %*\r\n')
        else:
            self.script = py
            py.write_text("#!" + sys.executable + "\n" + FAKE)
            py.chmod(0o700)
        self.starts = self.root / "starts.txt"
        self.log = str(self.root / "engine.log")
        self.first = ["--pack", "/d/packs/g", "--starts", str(self.starts), "--die-on-draft", "--draft", "dflash2", "--draft-model", "/p", "--draft-fallback", "none",
                      "--mtp-draft-vocab", "/d/mtp/rt/draft_vocab.bin"]
        self.plain = ["--pack", "/d/packs/g", "--starts", str(self.starts), "--die-on-draft"]
        card = mock.patch.object(server, "one_card_vram_mib", return_value=None)      # the card of the computer that runs this must not matter
        card.start()
        self.addCleanup(card.stop)

    def second(self, args, **cfg):
        """The arguments of the second start for a run config with these options."""
        return nodraft_retry_args({"args": list(args), **cfg}, None, list(args))

    def started(self):
        return self.starts.read_text().splitlines() if self.starts.exists() else []

    def test_the_retry_is_the_same_start_without_its_drafter(self):
        self.assertEqual(self.second(self.first), self.plain)
        self.assertEqual(self.second(["--mtp", "/d/mtp/rt", "--spec", "3", "--batch-mtp", "--kv", "int8"]), ["--spec", "3", "--kv", "int8"])
        self.assertIsNone(self.second(self.plain), "no drafter: nothing to leave out")

    def test_the_options_of_the_caller_stay_behind_the_others(self):
        extra = ["--loop-cd-think-ids", "1", "2"]
        self.assertEqual(nodraft_retry_args({"args": self.first}, None, [*self.first, *extra], extra), [*self.plain, *extra])

    def test_the_second_start_has_its_own_cost_table(self):
        """The engine learns a table for one command line. With the file of the first start, the second one would write over it."""
        cfg = {"args": list(self.first), "draft_costs": True}
        with mock.patch.dict(os.environ, {"STRATA_DRAFT_COSTS_DIR": str(self.root / "costs")}):
            first = server.engine_args(cfg, announce=False)
            second = nodraft_retry_args(cfg, None, first)
            self.assertEqual(second, server.engine_args({"args": list(self.plain), "draft_costs": True}, announce=False), "the table of a start that never had a drafter")
        table = lambda args: args[args.index("--draft-costs") + 1]
        self.assertNotEqual(table(first), table(second))

    def test_a_dflash2_that_does_not_start_is_left_out_and_one_line_says_so(self):
        engine = StrataEngine(str(self.script), self.first, log=self.log, retry_args=self.second(self.first))
        self.addCleanup(engine.close)
        self.assertTrue(engine.alive())
        starts = self.started()
        self.assertEqual(len(starts), 2, "one start with DFlash2, one more without it, never a third")
        self.assertIn("--draft dflash2", starts[0])
        self.assertNotIn("--draft", starts[1])
        self.assertEqual(engine.spawn[1], self.plain, "a later restart of this engine uses the arguments that worked")
        self.assertEqual(engine.info["drafting"], "off")
        self.assertEqual(engine.info["drafting_note"], "drafting: off (DFlash2 didn't start)", "what /metrics says")
        text = Path(self.log).read_text(encoding="utf-8")
        self.assertIn("starting it again without a drafter", text)
        self.assertIn("needs --draft-model PACK", text, "the engine's own reason stays in the log")

    def test_a_start_with_no_retry_arguments_fails_with_the_engines_reason(self):
        with self.assertRaises(EngineDied) as caught:
            StrataEngine(str(self.script), self.first, log=self.log)
        self.assertIn("exited before it was ready", str(caught.exception))
        self.assertIn("needs --draft-model PACK", str(caught.exception))
        self.assertEqual(len(self.started()), 1)

    def test_the_retry_is_one_start_only(self):
        both = [*self.first, "--die-always"]
        retry = [*self.plain, "--die-always"]
        with self.assertRaises(EngineDied) as caught:
            StrataEngine(str(self.script), both, log=self.log, retry_args=retry)
        self.assertIn("something else is wrong", str(caught.exception), "the second start's reason, not the first one's")
        self.assertEqual(len(self.started()), 2)

    def test_a_start_that_works_is_not_started_twice(self):
        ok = ["--pack", "/d/packs/g", "--starts", str(self.starts)]
        engine = StrataEngine(str(self.script), ok, log=self.log, retry_args=self.plain)
        self.addCleanup(engine.close)
        self.assertEqual(len(self.started()), 1)
        self.assertEqual(engine.info.get("drafting_note", ""), "")

    def test_a_start_that_ran_out_of_memory_is_repeated_without_its_drafter(self):
        first = [a for a in self.first if a != "--die-on-draft"] + ["--die-short"]
        nodraft = ["--pack", "/d/packs/g", "--starts", str(self.starts), "--die-short"]
        engine = StrataEngine(str(self.script), first, log=self.log, retry_args=self.second(first))
        self.addCleanup(engine.close)
        self.assertTrue(engine.alive())
        starts = self.started()
        self.assertEqual(len(starts), 2, "one start with DFlash2, one without a drafter")
        self.assertIn("--draft dflash2", starts[0])
        self.assertNotIn("--mtp", starts[1])
        self.assertNotIn("--draft", starts[1])
        self.assertEqual(engine.spawn[1], nodraft)
        self.assertEqual(engine.info["drafting"], "off")
        self.assertEqual(engine.info["drafting_note"], "drafting: off (the card was short of memory)")
        text = Path(self.log).read_text(encoding="utf-8")
        self.assertIn("short of memory", text)
        self.assertIn("expert cache: no room", text, "the engine's own reason stays in the log")

    def test_a_draft_layer_is_left_out_only_when_the_memory_was_short(self):
        layer = ["--pack", "/d/packs/g", "--starts", str(self.starts), "--mtp", "/d/mtp/rt"]
        with self.assertRaises(EngineDied) as caught:
            StrataEngine(str(self.script), [*layer, "--die-always"], log=self.log, retry_args=self.second([*layer, "--die-always"]))
        self.assertIn("something else is wrong", str(caught.exception))
        self.assertEqual(len(self.started()), 1)
        engine = StrataEngine(str(self.script), [*layer, "--die-short"], log=self.log, retry_args=self.second([*layer, "--die-short"]))
        self.addCleanup(engine.close)
        self.assertEqual(len(self.started()), 3)
        self.assertEqual((engine.info["drafting"], engine.info["drafting_note"]), ("off", "drafting: off (the card was short of memory)"))

    def test_the_reason_stays_when_the_second_start_needs_another_try(self):
        """The start without the drafter can still meet a GPU runtime that is not ready yet: /metrics says afterwards why there is no drafter."""
        tries = []
        real = server.transient_start_failure
        with mock.patch.object(server, "transient_start_failure", lambda *a: tries.append(1) or (len(tries) == 2 and len(self.started()) == 2) or real(*a)), \
                mock.patch.object(server.time, "sleep", lambda s: None):
            retry = [*self.plain, "--die-once", str(self.root / "died")]
            engine = StrataEngine(str(self.script), self.first, log=self.log, retry_args=retry)
        self.addCleanup(engine.close)
        self.assertEqual(len(self.started()), 3)
        self.assertEqual(engine.info["drafting_note"], "drafting: off (DFlash2 didn't start)")

    def test_the_reason_stays_after_the_engine_was_started_again(self):
        """An engine that was unloaded or died starts with the arguments that worked: /metrics still says why they have no drafter."""
        engine = StrataEngine(str(self.script), self.first, log=self.log, retry_args=self.second(self.first))
        self.addCleanup(engine.close)
        engine.restart()
        self.assertEqual(len(self.started()), 3)
        self.assertEqual((engine.info["drafting"], engine.info["drafting_note"]), ("off", "drafting: off (DFlash2 didn't start)"))

    def test_a_named_draft_layer_that_fails_is_not_taken_for_dflash2(self):
        layer = ["--pack", "/d/packs/g", "--starts", str(self.starts), "--draft", "mtp", "--mtp", "/d/mtp/rt", "--die-always"]
        with self.assertRaises(EngineDied) as caught:
            StrataEngine(str(self.script), layer, log=self.log, retry_args=self.second(layer))
        self.assertIn("something else is wrong", str(caught.exception))
        self.assertEqual(len(self.started()), 1)

    def test_the_same_arguments_are_not_a_retry(self):
        with self.assertRaises(EngineDied):
            StrataEngine(str(self.script), self.first, log=self.log, retry_args=list(self.first))
        self.assertEqual(len(self.started()), 1)


if __name__ == "__main__":
    unittest.main()
