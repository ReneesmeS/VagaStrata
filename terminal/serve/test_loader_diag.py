"""serve/loader_diag.py: when Windows ends the engine at its start because a DLL is missing, the start error names the DLL and the key of the run config.

    python -m unittest serve.test_loader_diag
"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from serve import loader_diag

NOT_FOUND = 0xC0000135


class MissingDll(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine, self.windows = Path(tmp.name) / "engine" / "vagastrata.exe", Path(tmp.name) / "windows"
        for p in (self.engine, self.engine.with_name("beside.dll"), self.windows / "kernel32.dll"):
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"")

    def missing(self):
        names = ["cublas64_13.dll", "KERNEL32.dll", "beside.dll", "api-ms-win-crt-heap-l1-1-0.dll"]
        with mock.patch.object(loader_diag, "pe_imports", return_value=names):
            return loader_diag.missing_files(self.engine, [self.windows])

    def test_only_a_file_that_is_nowhere_is_named(self):
        (self.windows / "KERNEL32.dll").write_bytes(b"")                # (the same file on Windows, a second one elsewhere)
        self.assertEqual(self.missing(), ["cublas64_13.dll"])

    def test_the_start_error_names_the_key_of_the_run_config(self):
        with mock.patch.object(loader_diag, "missing_files", return_value=["cublas64_13.dll"]):
            for code in (NOT_FOUND, NOT_FOUND - 2 ** 32):               # as an unsigned and as a signed number
                note = loader_diag.missing_note(code, self.engine)
                self.assertIn("cublas64_13.dll", note)
                self.assertIn('"lib_dirs" in the run config', note)
            self.assertEqual(loader_diag.missing_note(1, self.engine), "", "another reason")
        with mock.patch.object(loader_diag, "missing_files", return_value=[]):
            self.assertEqual(loader_diag.missing_note(NOT_FOUND, self.engine), "", "nothing to name")


if __name__ == "__main__":
    unittest.main()
