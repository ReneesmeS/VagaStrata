"""Per-user state locations: %LOCALAPPDATA%\\Strata on Windows, $XDG_STATE_HOME/strata elsewhere."""

import unittest
from pathlib import Path

from strata_control import paths


class StatePaths(unittest.TestCase):
    def test_windows_uses_localappdata(self):
        env = {"LOCALAPPDATA": "C:\\Users\\me\\AppData\\Local", "XDG_STATE_HOME": "/ignored"}
        self.assertEqual(paths.state_base(env, windows=True, home=Path("C:\\Users\\other")),
                         Path("C:\\Users\\me\\AppData\\Local") / "Strata")

    def test_windows_without_localappdata_falls_back_to_the_profile(self):
        self.assertEqual(paths.state_base({}, windows=True, home=Path("C:\\Users\\me")),
                         Path("C:\\Users\\me") / "AppData" / "Local" / "Strata")

    def test_posix_is_unchanged(self):
        self.assertEqual(paths.state_base({"XDG_STATE_HOME": "/x"}, windows=False), Path("/x") / "strata")
        self.assertEqual(paths.state_base({}, windows=False, home=Path("/home/me")),
                         Path("/home/me") / ".local" / "state" / "strata")


if __name__ == "__main__":
    unittest.main()
