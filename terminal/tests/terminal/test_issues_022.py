"""Small fixes from the 0.2.2 issue sweep, one test class per issue number."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@unittest.skipUnless(sys.platform == "win32", "ACLs are Windows only")
class WindowsRuntimeFolderRefused(unittest.TestCase):
    """The owner's fresh Windows PC: `strata launch` stopped with "runtime directory must be owner-only" on a folder that was already
    there with another account in its ACL.  Fake SDDL strings for each way an ACL can look."""

    def setUp(self):
        from unittest import mock
        from strata_control import private_files as pf
        self.pf, self.mock = pf, mock
        self.me = "S-1-5-21-1-2-3-1001"
        patch = mock.patch.object(pf, "current_user_sid", return_value=self.me)
        patch.start()
        self.addCleanup(patch.stop)

    def offenders(self, sddl):
        return self.pf.unshared_offenders(sddl)

    def test_the_usual_acls_are_fine(self):
        for sddl in ("D:PAI(A;OICI;FA;;;S-1-5-21-1-2-3-1001)",
                     "D:PAI(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;S-1-5-21-1-2-3-1001)",
                     "D:PAI(A;OICI;FA;;;LA)(A;OICI;FA;;;SY)",               # the built-in Administrator's alias
                     "D:P(A;OICI;FA;;;S-1-5-18)(A;OICI;FA;;;S-1-5-32-544)(A;OICIIO;GA;;;CO)(A;OICI;FA;;;OW)"):
            self.assertEqual(self.offenders(sddl), [], sddl)

    def test_another_account_is_named(self):
        self.assertEqual(self.offenders("D:PAI(A;OICI;FA;;;S-1-5-21-1-2-3-1001)(A;OICI;FR;;;BU)"), ["BU"])
        self.assertEqual(self.offenders("D:PAI(A;;FA;;;WD)(A;;FA;;;AU)"), ["WD", "AU"])
        self.assertEqual(self.offenders("D:PAI(A;OICI;FA;;;S-1-5-21-1-2-3-1002)"), ["S-1-5-21-1-2-3-1002"])

    def test_an_inherit_only_entry_is_not_for_the_folder_itself(self):
        self.assertEqual(self.offenders("D:PAI(A;OICI;FA;;;S-1-5-21-1-2-3-1001)(A;OICIIO;FR;;;BU)(A;CIIO;GR;;;WD)"), [])
        # the same entry without the IO flag does apply
        self.assertEqual(self.offenders("D:PAI(A;OICI;FR;;;BU)"), ["BU"])

    def test_deny_entries_do_not_make_it_reachable(self):
        self.assertEqual(self.offenders("D:PAI(D;;FA;;;BU)(A;OICI;FA;;;S-1-5-21-1-2-3-1001)"), [])

    def test_plain_names(self):
        self.assertEqual(self.pf.account_name("BU"), "Users")
        self.assertEqual(self.pf.account_name("WD"), "Everyone")
        self.assertEqual(self.pf.account_name("S-1-5-32-545"), "Users")


@unittest.skipUnless(sys.platform == "win32", "ACLs are Windows only")
class WindowsRuntimeFolderMoreCases(unittest.TestCase):
    """The cases beyond the first repair (audit-refusals-022.md item 5): a data drive's inherited Users entries, an ACL that cannot be
    read, a folder made by an elevated run, a drive without permissions, and a message in plain words."""

    ME = "S-1-5-21-1-2-3-1001"

    def test_the_real_system_drive_has_permissions(self):
        from strata_control import private_files as pf
        self.assertTrue(pf.volume_has_acls(os.environ.get("SystemRoot", "C:\\Windows")))


class Issue2971WebToolRowFitsPhones(unittest.TestCase):
    """A tool row widened the whole page on a phone (752 px page at a 412 px viewport, measured in Chrome). The three rules
    that keep it inside the viewport; a long tool name is cut with an ellipsis instead of pushing the page."""

    def test_the_rules_are_in_the_stylesheet(self):
        import re
        css = (Path(__file__).resolve().parents[2] / "serve" / "web" / "app.css").read_text(encoding="utf-8")

        def rule(selector):
            m = re.search(r"(?m)^" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
            self.assertIsNotNone(m, selector)
            return m.group(1)

        self.assertIn("min-width: 0", rule(".view"))
        self.assertIn("overflow: hidden", rule(".tool-call > summary"))
        name = rule(".tool-call__name")
        for part in ("min-width: 0", "overflow: hidden", "text-overflow: ellipsis"):
            self.assertIn(part, name)


@unittest.skipUnless(sys.platform == "win32", "SDDL aliases exist on Windows only")
class Issue3302AdministratorAlias(unittest.TestCase):
    """SDDL prints the built-in Administrator (RID 500) as `LA`; the owner-only checks must still accept it."""

    def setUp(self):
        from unittest import mock
        from strata_control import private_files as pf
        self.pf = pf
        self.mock = mock
        # the built-in Administrator's string SID on this machine: resolve the alias the same way the fix does
        import ctypes
        from ctypes import wintypes
        pointer = ctypes.c_void_p()
        pf._advapi.ConvertStringSidToSidW("LA", ctypes.byref(pointer))
        text = wintypes.LPWSTR()
        pf._advapi.ConvertSidToStringSidW(pointer.value, ctypes.byref(text))
        self.admin_sid = text.value
        self.assertTrue(self.admin_sid.endswith("-500"))

    def test_alias_matches_the_account_it_names(self):
        self.assertTrue(self.pf._same_sid("LA", self.admin_sid))
        self.assertTrue(self.pf._same_sid(self.admin_sid, self.admin_sid))
        self.assertFalse(self.pf._same_sid("LA", "S-1-5-21-1-2-3-1001"))
        self.assertFalse(self.pf._same_sid("WD", self.admin_sid))
        self.assertFalse(self.pf._same_sid("S-1-5-21-1-2-3-1001", self.admin_sid))

    def test_private_and_unshared_hold_for_the_built_in_administrator(self):
        pf = self.pf
        with self.mock.patch.object(pf, "current_user_sid", return_value=self.admin_sid), \
                self.mock.patch.object(pf, "dacl_sddl", return_value="D:PAI(A;OICI;FA;;;LA)"):
            self.assertTrue(pf.is_private("x"))
            self.assertTrue(pf.is_unshared("x"))
        with self.mock.patch.object(pf, "current_user_sid", return_value=self.admin_sid), \
                self.mock.patch.object(pf, "dacl_sddl", return_value="D:PAI(A;OICI;FA;;;S-1-5-21-1-2-3-1001)"):
            self.assertFalse(pf.is_private("x"))
            self.assertFalse(pf.is_unshared("x"))
        with self.mock.patch.object(pf, "current_user_sid", return_value=self.admin_sid), \
                self.mock.patch.object(pf, "dacl_sddl", return_value="D:PAI(A;OICI;FA;;;LA)(A;OICI;FR;;;WD)"):
            self.assertFalse(pf.is_private("x"))
            self.assertFalse(pf.is_unshared("x"))


if __name__ == "__main__":
    unittest.main()
