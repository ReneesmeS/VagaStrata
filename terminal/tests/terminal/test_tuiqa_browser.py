"""The start message promises a browser only when one will open (--open)."""

from __future__ import annotations

import contextlib
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock


class StartMessage(unittest.TestCase):
    def narrate(self, opens: bool) -> str:
        from serve import server
        d = tempfile.mkdtemp()
        log = Path(d) / "engine.log"
        log.write_text("strata generate: expert arena: resident, 31.64 GiB\n", encoding="utf-8")
        done, out = threading.Event(), io.StringIO()
        with mock.patch.object(server, "OPENS_BROWSER", opens), contextlib.redirect_stdout(out):
            t = threading.Thread(target=server.narrate_start, args=(str(log), 0, [], done))
            t.start()
            time.sleep(0.8)
            done.set()
            t.join(5)
        return out.getvalue()

    def test_the_browser_is_promised_only_with_open(self):
        self.assertNotIn("browser", self.narrate(False))
        self.assertIn("the server says when it is ready", self.narrate(False))
        self.assertIn("the browser opens when it is ready", self.narrate(True))


if __name__ == "__main__":
    unittest.main()
