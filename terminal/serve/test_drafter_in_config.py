"""The run config names the drafter, and the server starts the engine with these options as they are written (serve/drafter.py).

    python -m unittest serve.test_drafter_in_config
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from serve import drafter, server

ARGS = ["--native", "/m/x.gguf", "--draft", "dflash2", "--draft-model", "/m/d.pack", "--draft-tap", "block-input", "--spec", "8", "--draft-conf", "0.5"]
LAYER = ["--native", "/m/x.gguf", "--mtp", "/m/mtp-rt", "--spec", "3", "--spec-min-p", "0.5", "--kv", "int8"]


#: Options that the server adds by itself only when the engine program knows them.
KNOWN = b"--draft-costs --draft-costs-key --conversation-cache-min-tokens --prompt-cache-spread --loop-cd-think-ids --tail-role-token --vram-elastic"


def start_args(cfg, vram=8151.0, exe=None, announce=True):
    """engine_args on a computer with one card of `vram` MiB, and what it printed."""
    out = io.StringIO()
    with mock.patch.object(server, "one_card_vram_mib", return_value=vram), contextlib.redirect_stdout(out):
        return server.engine_args(cfg, exe, announce=announce), out.getvalue()


def config_of_the_docs():
    """The run config of docs/RUN.md; None where the docs are not there."""
    page = Path(__file__).resolve().parents[2] / "docs" / "RUN.md"
    if not page.is_file():
        return None
    return json.loads(next(b for b in page.read_text(encoding="utf-8").split("```") if b.startswith("json") and '"args"' in b)[len("json"):])


class DrafterInConfig(unittest.TestCase):
    def test_its_options_stay_as_they_are(self):
        for args in (ARGS, LAYER):
            for choice in ({}, {"drafting": "auto"}, {"drafting": "dflash2"}, {"model_name": "another-model"}, {"backend": "cuda"}):
                self.assertEqual(start_args({"args": list(args), "model_name": "Qwen4-35B-A3B", **choice})[0], args, choice)

    def test_the_run_config_of_the_docs_reaches_the_engine_as_it_is_written(self):
        """docs/RUN.md: the server adds nothing, takes nothing out and changes no value, with an engine program that knows each option the server could add.
        Today it has no memory figures for this model, so the size of the card changes nothing either (strata_control/vram_fit.py)."""
        cfg = config_of_the_docs()
        if cfg is None:
            self.skipTest("no docs here")
        self.assertIn("--draft", cfg["args"])
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "vagastrata.exe"
            exe.write_bytes(KNOWN)
            for vram in (None, 8151.0, 6141.0):
                self.assertEqual(start_args(dict(cfg), vram, str(exe))[0], cfg["args"], vram)

    def test_the_off_switch_leaves_out_each_drafter_option_of_the_docs(self):
        cfg = config_of_the_docs()
        if cfg is None:
            self.skipTest("no docs here")
        args, want = cfg["args"], []
        for i, a in enumerate(args):
            if not a.startswith("--draft") and not (i and args[i - 1].startswith("--draft")):
                want.append(a)
        self.assertLess(len(want), len(args) - 10)
        self.assertEqual(start_args({**cfg, "drafting": "off"})[0], want)

    def test_a_number_in_the_list_is_text_for_the_engine(self):
        self.assertEqual(start_args({"args": ["--native", "/m/x.gguf", "--draft", "dflash2", "--spec", 8, "--draft-conf", 0.5]})[0],
                         ["--native", "/m/x.gguf", "--draft", "dflash2", "--spec", "8", "--draft-conf", "0.5"])
        self.assertEqual(start_args({"args": ["--native", "/m/x.gguf", "--max-context", 4096], "user_args": ["--spec", 4]})[0],
                         ["--native", "/m/x.gguf", "--max-context", "4096", "--spec", "4"])

    def test_the_options_set_by_hand_win(self):
        """"user_args" (the Settings of the web page write it) goes over "args" at each start; an option edited in "args" itself stays."""
        out = start_args({"args": list(ARGS), "user_args": ["--spec", "4", "--kv", "int8"]})[0]
        self.assertEqual((out.count("--spec"), out[out.index("--spec") + 1], out[out.index("--kv") + 1]), (1, "4", "int8"))
        self.assertEqual(out[out.index("--draft-conf") + 1], "0.5", "the other options stay")
        written = [*ARGS]
        written[written.index("--spec") + 1] = "6"
        out = start_args({"args": list(ARGS), "args_written": written})[0]
        self.assertEqual((out[out.index("--spec") + 1], sorted(out)), ("8", sorted(ARGS)), "the same options; an edited one can move to the end")

    def test_arguments_that_are_only_worked_out_print_nothing(self):
        cfg = {"args": list(LAYER), "mtp": False, "vision": {"exe": "/v"}, "parallel": 12, "pool_cores": "none"}
        said, quiet = start_args(cfg), start_args(cfg, announce=False)
        self.assertEqual(said[0], quiet[0])
        self.assertEqual(quiet[1], "")
        for word in ('"mtp": false', '"vision" section', '"parallel": 12', '"pool_cores"'):
            self.assertIn(word, said[1])

    def test_old_keys_that_name_a_drafter_are_said_to_be_unused(self):
        self.assertEqual(drafter.unused_keys({"args": ARGS, "drafting": "off", "draft_model": None}), [])
        self.assertEqual(drafter.unused_keys({"dflash2": {"pack": "/m/d.pack", "tap": "block-input"}, "draft_vocab": "/m/v.bin", "drafting": "MTP"}),
                         ['"dflash2"', '"draft_vocab"', '"drafting": "mtp"'])

    def test_the_off_switch_starts_without_the_drafter(self):
        self.assertEqual(start_args({"args": list(ARGS), "drafting": "off"})[0], ["--native", "/m/x.gguf", "--spec", "8"])
        self.assertEqual(start_args({"args": list(LAYER), "drafting": "off"})[0], ["--native", "/m/x.gguf", "--spec", "3", "--kv", "int8"])

    def test_a_start_with_dflash2_says_so(self):
        self.assertIn("[strata] drafting: DFlash2", start_args({"args": list(ARGS)})[1])
        self.assertEqual(start_args({"args": list(LAYER)})[1], "")
        self.assertIn("[strata] drafting: DFlash2", start_args({"args": ["--draft", "auto", "--mtp", "/m/mtp-rt", "--draft-model", "/m/d.pack"]})[1])
        self.assertIn("[strata] drafting: the draft layer", start_args({"args": ["--draft", "mtp", "--mtp", "/m/mtp-rt"]})[1])

    def test_the_draft_layer_switch_does_not_touch_dflash2(self):
        with_folder = [*ARGS, "--mtp", "/m/mtp-rt"]             # with DFlash2, --mtp only names the folder of the draft vocabulary
        self.assertEqual(start_args({"args": list(with_folder), "mtp": False})[0], with_folder)
        self.assertEqual(start_args({"args": list(LAYER), "mtp": False})[0], ["--native", "/m/x.gguf", "--spec", "3", "--kv", "int8"])

    def test_what_the_metrics_say(self):
        started = "[strata] engine started: engine --serve --draft dflash2\n"
        self.assertEqual(drafter.engine_info(ARGS, started + "strata serve: DFlash2 drafter on (/m/d.pack)\n"), {"drafting": "dflash2", "drafting_note": ""})
        self.assertEqual(drafter.engine_info(ARGS), {"drafting": "dflash2", "drafting_note": ""}, "without a log there is nothing to say against it")
        self.assertEqual(drafter.engine_info(LAYER), {"drafting": "mtp", "drafting_note": ""})
        self.assertEqual(drafter.engine_info(["--spec", "2"]), {"drafting": "off", "drafting_note": ""})
        fell_back = drafter.engine_info([*ARGS, "--mtp", "/m/mtp-rt"], started + "strata generate: the MTP drafts instead\n")
        self.assertEqual(fell_back, {"drafting": "mtp", "drafting_note": "drafting: the draft layer (DFlash2 didn't start)"})
        left_out = drafter.engine_info(["--spec", "2"], started, drafter.SHORT_OF_VRAM)
        self.assertEqual(left_out, {"drafting": "off", "drafting_note": "drafting: off (the card was short of memory)"})
        self.assertEqual(drafter.engine_info(LAYER, "", drafter.DIDNT_START)["drafting_note"], "", "this start has a drafter: an old reason is not about it")


if __name__ == "__main__":
    unittest.main()
