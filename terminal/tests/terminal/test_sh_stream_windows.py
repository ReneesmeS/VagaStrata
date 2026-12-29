"""#3895: STRATA_SH_STREAM=1 (the shared expert on its own stream) together with --kv-resident failed the engine on its first request on one
Windows RX 6900 XT ("verify: unspecified launch failure"). A person who set it by hand gets one warning line at the start. Nothing is refused.
"""
from __future__ import annotations

import unittest
from unittest import mock

from serve import server


class StartWarning(unittest.TestCase):
    CFG = {"backend": "hip", "args": ["--kv", "int8", "--kv-resident", "32768"]}

    def test_a_hand_set_fork_with_kv_streaming_on_windows_warns_once_per_start(self):
        with mock.patch.object(server.os, "name", "nt"):
            note = server.sh_stream_warning({"STRATA_SH_STREAM": "1"}, self.CFG)
        self.assertIn("#3895", note)
        self.assertIn("WARNING", note)
        self.assertIn("take STRATA_SH_STREAM out", note)

    def test_no_warning_without_the_combination(self):
        with mock.patch.object(server.os, "name", "nt"):
            self.assertIsNone(server.sh_stream_warning({}, self.CFG))
            self.assertIsNone(server.sh_stream_warning({"STRATA_SH_STREAM": "0"}, self.CFG))
            self.assertIsNone(server.sh_stream_warning({"STRATA_SH_STREAM": "1"}, {"backend": "hip", "args": ["--kv", "int8"]}))
        with mock.patch.object(server.os, "name", "posix"):
            self.assertIsNone(server.sh_stream_warning({"STRATA_SH_STREAM": "1"}, self.CFG))

    def test_child_env_prints_it_and_still_passes_the_variable(self):
        cfg = {**self.CFG, "env": {"STRATA_SH_STREAM": "1"}}
        with mock.patch.object(server.os, "name", "nt"), mock.patch("builtins.print") as shown, \
                mock.patch.object(server, "hip_env_guard", return_value=[]), mock.patch.object(server, "hip_auto_devices", return_value=None):
            env = server.child_env(cfg)
        self.assertEqual(env["STRATA_SH_STREAM"], "1")                       # nothing is taken away
        self.assertTrue(any("#3895" in str(call.args[0]) for call in shown.call_args_list if call.args))


if __name__ == "__main__":
    unittest.main()
