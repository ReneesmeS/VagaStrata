"""On a Mac, the server's telemetry reads the IOKit registry (`ioreg`) for each reading. The Mac is named with sys.platform, nothing real is started."""

from __future__ import annotations

import unittest
from unittest import mock

from serve import telemetry


REGISTRY = ('+-o AGXAcceleratorG16X  <class AGXAcceleratorG16X>\n    "model" = "Apple M5 Max"\n'
            '    "PerformanceStatistics" = {"Device Utilization %"=12,"In use system memory"=123456}\n')


class OneRegistryRead(unittest.TestCase):
    def test_live_readings_still_read_the_registry_each_time(self):
        calls = []

        def run(argv, *a, **kw):
            calls.append(list(argv))
            return mock.Mock(stdout=REGISTRY, returncode=0)
        with mock.patch.object(telemetry.sys, "platform", "darwin"), mock.patch.object(telemetry._Metal, "_first", [], create=True), mock.patch.object(telemetry._Metal, "_recent", [], create=True), \
                mock.patch.object(telemetry.subprocess, "run", side_effect=run), mock.patch.object(telemetry, "metal_working_set", return_value=1):
            clock = [1000.0]
            with mock.patch.object(telemetry.time, "monotonic", side_effect=lambda: clock[0]):
                g = telemetry.gpu_reader(0)
                self.assertEqual((g.ok(), g.name()), (True, "Apple M5 Max"))
                before = len(calls)
                for _ in range(2):                          # the server's polls, seconds apart
                    clock[0] += 2.0
                    self.assertEqual(g.read()["util"], 12)
        self.assertEqual(len(calls) - before, 2, "the server's telemetry keeps reading the load live")


if __name__ == "__main__":
    unittest.main()
