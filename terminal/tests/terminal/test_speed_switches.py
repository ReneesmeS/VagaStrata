"""The speed switches (strata_control/speed_switches.py): their names, their defaults and where each one applies."""
from __future__ import annotations

import json
import unittest

from strata_control import speed_switches as W


ENV = {      # what each switch writes outside its default
    "faster_long_prompts": {"STRATA_KVA": "1"},
    "faster_12gb_nvidia": {"STRATA_ROUTE_PRIOR": "1.5"},
    "faster_radeon_9000": {"STRATA_PCIE_FRAC_DEFAULT": "old"},
    "route_tail_skip": {"STRATA_ROUTE_TAIL_SKIP": "7"},          # 0.2.16: a choice; 0.2.17: Off by default, On = 7 (test_tail_skip_choice.py)
    "inkling_turbo": {"STRATA_INK_TAIL_SKIP": "turbo"},        # Inkling opt-in tail skip, Terminal only (test_turbo_flags.py)
    "inkling_fast_kernels": {"STRATA_INK_FAST_KERNELS": "1"},   # Inkling opt-in fast kernel set of the R9700, Terminal only (test_fast_kernels_flag.py)
    "qwen_defaults_026": {"STRATA_DEFAULTS": "026"},         # the Terminal's troubleshooting switch: not in the app
}
DEFAULT = {"faster_long_prompts": "off", "faster_12gb_nvidia": "off", "faster_radeon_9000": "on", "route_tail_skip": "off", "inkling_turbo": "off", "inkling_fast_kernels": "off", "qwen_defaults_026": "off"}
RTX3060 = {"name": "NVIDIA GeForce RTX 3060", "vendor": "nvidia", "arch": "86", "vram_gb": 12.0}
RTX4070S = {"name": "NVIDIA GeForce RTX 4070 SUPER", "vendor": "nvidia", "arch": "89", "vram_gb": 12.0}
RTX4060TI16 = {"name": "NVIDIA GeForce RTX 4060 Ti 16GB", "vendor": "nvidia", "arch": "89", "vram_gb": 16.0}
R9700 = {"name": "AMD Radeon AI PRO R9700", "vendor": "amd", "arch": "gfx1201"}
RX7900 = {"name": "AMD Radeon RX 7900 XTX", "vendor": "amd", "arch": "gfx1100"}
STRIX = {"name": "AMD Radeon 8060S", "vendor": "amd", "arch": "gfx1151", "uma": True}
RTX = {"name": "NVIDIA GeForce RTX 4090", "vendor": "nvidia", "arch": "89"}
# A Qwen3.8-Flash-Next run config (the original, Swift, Coder, Unsloth, Gyro, NVFP4): setup writes no "arch" for it.  Qwen3.6-35B-A3B has an engine path of its own: "arch".
QWEN = {"model_name": "qwen3.8-flash-next-iq3_s", "backend": "cuda", "args": ["--native", "m.gguf"], "env": {"PATH": "/bin"}}
QWEN36 = {"arch": "qwen35moe", "model_name": "qwen3.6-35b-a3b-ud-q4_k_xl", "backend": "cuda", "args": ["--native", "m.gguf"], "env": {"PATH": "/bin"}}
DEEPSEEK = {"arch": "deepseek41", "exe": "C:/s/engine-dsv41/0.1.52-win/strata-dsv41.exe", "args": ["--pack", "p"], "env": {"DS4_ASYNC_T": "4"}}


def ids(cfg, gpus, backend=None):
    """The two-state switches the app would show (the Terminal-only one, and the route tail skip choice of test_tail_skip_choice.py, are tested apart)."""
    return [s.id for s in W.applicable(cfg, gpus, backend) if not s.terminal_only and not s.choices]


class Contract(unittest.TestCase):
    def test_five_switches_with_the_contract_names_and_their_defaults(self):
        self.assertEqual([s.id for s in W.SWITCHES], list(ENV))
        for s in W.SWITCHES:
            self.assertEqual(dict(s.env), ENV[s.id], s.id)
            self.assertEqual(s.default, DEFAULT[s.id], s.id)

    def test_an_effect_text_says_what_the_feature_does_in_plain_words(self):
        for s in W.SWITCHES:
            if s.choices:                                     # a value to choose (test_tail_skip_choice.py): its note says what the numbers do
                self.assertTrue(s.choice_note, s.id)
            elif s.words:                                     # a choice between two named options: the text names the other one
                self.assertIn("Choose " + dict(s.words)["off"], s.effect, s.id)
            elif not s.terminal_only:
                self.assertRegex(s.effect, r"Off by default" if s.default == "off" else r"[Tt]urn off", s.id)
            self.assertNotRegex(s.effect, r"STRATA_|DS4_|--|env", s.id)
        self.assertEqual(W.SWITCHES[0].effect, "Reads very long prompts faster by approximating part of the work. Off by default: answers about long documents can miss or mix up details.")

    def test_where_each_switch_applies(self):
        self.assertEqual(ids(QWEN, [RTX]), ["faster_long_prompts"])
        self.assertEqual(ids({**QWEN, "backend": "hip"}, [RX7900]), ["faster_long_prompts"])
        self.assertEqual(ids({**QWEN, "backend": "hip"}, [STRIX]), ["faster_long_prompts"], "Strix Halo is gfx1151, not gfx12")
        self.assertEqual(ids({**QWEN, "backend": "hip"}, [R9700]), ["faster_long_prompts", "faster_radeon_9000"])
        self.assertEqual(ids({"model_name": "qwen3.8-flash-next-iq3_s"}, [R9700], "hip"), ["faster_long_prompts", "faster_radeon_9000"], "the installed engine's backend when the config has none")
        self.assertEqual(ids({**QWEN, "backend": "hip"}, [{"name": "AMD Radeon RX 9070 XT", "vendor": "amd"}]), ["faster_long_prompts", "faster_radeon_9000"])
        self.assertEqual(ids({**QWEN, "backend": "cuda"}, [RTX, R9700]), ["faster_long_prompts"], "the Radeon switch needs the HIP engine")
        for backend in ("sycl", "metal", "cpu", None):
            self.assertEqual(ids({**QWEN, "backend": backend}, [R9700]), [], backend)
        self.assertEqual(ids(DEEPSEEK, [R9700]), [], "a DeepSeek config (no longer run): no switch")
        self.assertEqual(ids({"exe": "C:/x/strata-dsv41.exe"}, [RTX]), [], "found by the engine's name too")

    def test_faster_answers_on_12gb_nvidia_cards_only_where_the_engine_routing_default_applies(self):
        """The engine turns residency-biased routing on by default on a DISCRETE NVIDIA card of 13 GiB or less in a CUDA build (the Flash-Next shape)."""
        self.assertEqual(ids(QWEN, [RTX3060]), ["faster_long_prompts", "faster_12gb_nvidia"])
        self.assertEqual(ids(QWEN, [RTX4070S]), ["faster_long_prompts", "faster_12gb_nvidia"])
        self.assertEqual(ids(QWEN, [{**RTX3060, "vram_gb": 13.0}]), ["faster_long_prompts", "faster_12gb_nvidia"], "13 GiB counts")
        self.assertEqual(ids(QWEN, [{**RTX3060, "vram_gb": 13.5}]), ["faster_long_prompts"])
        self.assertEqual(ids(QWEN, [RTX4060TI16]), ["faster_long_prompts"], "16 GB is not a 12 GB card")
        self.assertEqual(ids(QWEN, [RTX]), ["faster_long_prompts"])
        self.assertEqual(ids(QWEN, [RTX3060, RTX]), ["faster_long_prompts", "faster_12gb_nvidia"], "one small card among others")
        self.assertEqual(ids(QWEN, [{**RTX3060, "uma": True}]), ["faster_long_prompts"], "not a chip that shares system memory")
        self.assertEqual(ids(QWEN, [{**RTX3060, "integrated": True}]), ["faster_long_prompts"])
        self.assertEqual(ids(QWEN, [{**RTX3060, "usable": False}]), ["faster_long_prompts"])
        self.assertEqual(ids({**QWEN, "backend": "hip"}, [{"name": "AMD Radeon RX 7700 XT", "vendor": "amd", "arch": "gfx1101", "vram_gb": 12.0}]), ["faster_long_prompts"], "not a Radeon")
        self.assertEqual(ids({**QWEN, "backend": "sycl"}, [RTX3060]), [], "not a CUDA build")
        self.assertEqual(ids(QWEN36, [RTX3060]), [], "Qwen3.6-35B-A3B: the routing needs 512 experts")
        self.assertEqual(ids(QWEN, [{"name": "GeForce RTX 3060", "vram_gb": 12.0}]), ["faster_long_prompts", "faster_12gb_nvidia"], "no vendor reported: the name decides")
        self.assertEqual(ids(QWEN, [{"name": "Mystery card", "vram_gb": 12.0}]), ["faster_long_prompts"])

    def test_the_12gb_switch_is_off_by_default_and_on_writes_route_prior_1_5(self):
        # 0.2.8 (owner, 2026-10-29, #4402): off by default; a default launch carries nothing, so the engine runs as 0.2.6 did
        env = {"PATH": "/bin"}
        self.assertFalse(W.is_on({}, "faster_12gb_nvidia"))
        self.assertEqual(W.set_switch(env, "faster_12gb_nvidia", False), env, "Off is the default: it writes nothing")
        on = W.set_switch(env, "faster_12gb_nvidia", True)
        self.assertEqual(on, {"PATH": "/bin", "STRATA_ROUTE_PRIOR": "1.5"})
        self.assertTrue(W.is_on(on, "faster_12gb_nvidia"))
        self.assertEqual(W.set_switch(on, "faster_12gb_nvidia", False), env, "back to Off removes the entry")
        # the 0.2.7 Off wrote STRATA_ROUTE_PRIOR=0: that file is in the default state now, and On replaces it with 1.5
        self.assertFalse(W.is_on({"STRATA_ROUTE_PRIOR": "0"}, "faster_12gb_nvidia"))
        self.assertEqual(W.set_switch({"STRATA_ROUTE_PRIOR": "0"}, "faster_12gb_nvidia", True), {"STRATA_ROUTE_PRIOR": "1.5"})
        self.assertEqual(W.set_switch({"STRATA_ROUTE_PRIOR": "0"}, "faster_12gb_nvidia", False), {})
        sw = W.BY_ID["faster_12gb_nvidia"]
        self.assertEqual(sw.default, "off")
        self.assertIn("faster on 12 GB cards", sw.effect)
        self.assertIn("Off by default", sw.effect)
        self.assertIn("long agent sessions it can repeat itself", sw.effect)

    def test_the_terminal_only_switch_is_for_qwen_and_never_in_the_app(self):
        sw = W.BY_ID["qwen_defaults_026"]
        self.assertTrue(sw.terminal_only)
        self.assertEqual(dict(sw.env), {"STRATA_DEFAULTS": "026"})
        self.assertNotIn("qwen_defaults_026", [s.id for s in W.app_switches()])
        for cfg, gpus in ((QWEN, [RTX]), (QWEN36, [RTX]), ({**QWEN, "backend": "sycl"}, []), ({**QWEN, "backend": "cpu"}, [])):
            self.assertIn("qwen_defaults_026", [s.id for s in W.applicable(cfg, gpus)])
        self.assertNotIn("qwen_defaults_026", [s.id for s in W.applicable(DEEPSEEK, [RTX])], "a DeepSeek config gets no switch")
        self.assertEqual(W.set_switch({"PATH": "/bin"}, sw, True), {"PATH": "/bin", "STRATA_DEFAULTS": "026"})
        self.assertFalse(W.is_on({}, sw))
        self.assertEqual(W.set_switch({"STRATA_DEFAULTS": "026"}, sw, False), {})

    def test_faster_long_prompts_is_for_qwen38_flash_next_only(self):
        """KVA was measured on the 48-layer / 512-expert Flash-Next shape and the engine declines other shapes: no row for Qwen3.6-35B-A3B (arch qwen35moe) or DeepSeek."""
        self.assertEqual(ids(QWEN36, [RTX]), [], "Qwen3.6-35B-A3B on CUDA: no KVA row")
        self.assertEqual(ids({**QWEN36, "backend": "hip"}, [RX7900]), [], "on HIP too")
        self.assertEqual(ids({**QWEN36, "backend": "hip"}, [R9700]), ["faster_radeon_9000"], "the Radeon switch is not tied to the model's shape")
        for family in ("qwen3.8-flash-next-iq3_s", "swift-1.5-iq3_s", "qwen3.8-flash-next-coder-iq3_s", "qwen3.8-flash-next-unsloth-ud-q4_k_xl",
                       "qwen3.8-flash-next-gyro-gyro-s", "qwen3.8-flash-next-nvfp4-nvfp4"):
            self.assertEqual(ids({**QWEN, "model_name": family}, [RTX]), ["faster_long_prompts"], family)
        self.assertEqual(ids(DEEPSEEK, [RTX]), [])

    def test_outside_the_default_and_back_is_the_identical_environment(self):
        env = {"PATH": "/bin", "STRATA_PREFILL": "2"}
        for s in W.SWITCHES:
            other = W.set_switch(env, s, s.default != "on")           # KVA on, the other two off
            self.assertEqual(other, {**env, **ENV[s.id]})
            self.assertTrue(W.is_set(other, s))
            self.assertEqual(W.is_on(other, s), s.default != "on")
            back = W.set_switch(other, s, s.default == "on")
            self.assertEqual(json.dumps(back), json.dumps(env), s.id)

    def test_kva_is_off_by_default_and_an_earlier_builds_zero_shows_as_off(self):
        self.assertFalse(W.is_on({}, "faster_long_prompts"))
        self.assertTrue(W.is_on({"STRATA_KVA": "1"}, "faster_long_prompts"))
        self.assertFalse(W.is_on({"STRATA_KVA": "0"}, "faster_long_prompts"), "stored by the old off switch: harmless, and Off is what it is now")
        self.assertFalse(W.is_on({"STRATA_KVA": "yes"}, "faster_long_prompts"), "only 1 turns it on")
        self.assertEqual(W.set_switch({"PATH": "/bin", "STRATA_KVA": "0"}, "faster_long_prompts", False), {"PATH": "/bin"}, "choosing Off cleans it up")


class PictureReaderGone(unittest.TestCase):
    """0.2.16: the "Picture reader" row (STRATA_VISION_TOWER=mtmd for llama.cpp's reader) is gone with llama.cpp's reader: Strata's own reader is the only
    one.  No switch, app row or Terminal row offers it any more; a run config that still carries the entry is left as it is (strata-vision ignores it)."""
    PICS = {**QWEN, "vision": {"exe": "strata-vision", "mmproj": "mm.gguf", "model": "m.gguf", "gpu": True}}

    def test_no_switch_names_the_reader(self):
        self.assertNotIn("picture_reader", W.BY_ID)
        self.assertNotIn("STRATA_VISION_TOWER", W.env_names())
        for backend, gpus in (("cuda", [RTX]), ("hip", [R9700]), ("hip", [STRIX]), ("sycl", []), ("metal", []), ("cpu", []), (None, [])):
            self.assertNotIn("picture_reader", ids({**self.PICS, "backend": backend}, gpus), backend)


if __name__ == "__main__":
    unittest.main()
