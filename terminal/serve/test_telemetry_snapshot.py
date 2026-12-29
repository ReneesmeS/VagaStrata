"""The record of GET /v1/telemetry (serve/telemetry_snapshot.py): null is not zero, an incomplete slot report gives no count, and each card keeps its own numbers."""
import json
import unittest

from serve.telemetry_snapshot import complete_slots, telemetry_snapshot


def slots(n, busy):
    return [{"slot": i, "state": "decoding" if i < busy else "idle"} for i in range(n)]


class TelemetrySnapshotTests(unittest.TestCase):
    def test_the_occupied_slots_need_a_complete_report(self):
        metrics, status = {"live": {"slots": slots(8, 6)}}, {"concurrency": {"serving": 8}}
        self.assertEqual(telemetry_snapshot(metrics, status)["work"]["occupied_slots"], 6)
        metrics["live"]["slots"].pop()                                            # one slot is missing
        self.assertIsNone(telemetry_snapshot(metrics, status)["work"]["occupied_slots"])
        metrics["live"]["slots"].append({"slot": 0, "state": "decoding"})         # the same slot twice
        self.assertIsNone(telemetry_snapshot(metrics, status)["work"]["occupied_slots"])
        many = telemetry_snapshot({"live": {"slots": slots(70, 70)}}, {"concurrency": {"serving": 70}})
        self.assertEqual(len(many["work"]["slots"]), 64)                          # the list is bounded, so the count is not known
        self.assertIsNone(many["work"]["occupied_slots"])

    def test_a_slot_with_an_unknown_state_or_number_makes_the_report_incomplete(self):
        for bad in ({"slot": 1, "state": "paused"}, {"slot": True, "state": "idle"}, {"slot": 2, "state": "idle"}, "slot 1"):
            self.assertIsNone(complete_slots({"slots": [{"slot": 0, "state": "idle"}, bad], "slots_effective": 2}), bad)
        self.assertEqual(len(complete_slots({"slots": slots(2, 1), "slots_effective": 2})), 2)

    def test_zero_is_not_unknown(self):
        s = telemetry_snapshot({"live": {"queued": 0, "tok_s": 0}, "hardware": {}, "totals": {"requests": 0}}, {"concurrency": {"serving": 1}})
        self.assertEqual((s["work"]["queued"], s["rates"]["answer_tok_s"], s["totals"]["requests"]), (0, 0, 0))
        self.assertIsNone(s["rates"]["prefill_tok_s"])
        self.assertIsNone(telemetry_snapshot({"live": {"tok_s": float("nan"), "queued": True}}, {})["rates"]["answer_tok_s"])

    def test_each_card_keeps_its_own_link_and_power_limit(self):
        cards = [{"index": 0, "name": "GPU-0", "pcie_gen": 5, "pcie_width": 8, "pcie_width_max": 16, "power_limit": 180.0},
                 {"index": 1, "name": "GPU-1", "pcie_gen": 5, "pcie_width": 4, "pcie_width_max": 4, "power_limit": 170.0}]
        rows = telemetry_snapshot({"hardware": {"gpus": cards}}, {})["devices"]
        self.assertEqual([(r["pcie_gen"], r["pcie_width"], r["pcie_width_max"], r["power_limit"]) for r in rows], [(5, 8, 16, 180.0), (5, 4, 4, 170.0)])

    def test_one_card_without_a_list_is_one_row_and_several_are_none(self):
        hardware = {"gpu_mem_used": 5, "gpu_pcie_gen": 5, "gpu_pcie_width": 8, "gpu_power_limit": 180.0}
        one = telemetry_snapshot({"hardware_static": {"gpu_count": 1, "gpu_name": "One card"}, "hardware": hardware}, {})["devices"]
        self.assertEqual([(r["name"], r["mem_used"], r["pcie_width"], r["power_limit"]) for r in one], [("One card", 5, 8, 180.0)])
        self.assertEqual(telemetry_snapshot({"hardware_static": {"gpu_count": 2, "gpu_name": "Two cards"}, "hardware": hardware}, {})["devices"], [])

    def test_the_last_requests_go_out_without_their_texts(self):
        rows = [{"id": i, "time": 5.0, "finish": "stop", "output_tokens": 7, "prompt": "a private text", "address": "10.0.0.7"} for i in range(60)]
        recent = telemetry_snapshot({"requests": [*rows[:3], "not a row", *rows[3:]]}, {})["recent"]
        self.assertEqual([r["id"] for r in recent], list(range(49)), "the first 50 rows, without the one that is no record")
        self.assertEqual(set(recent[0]), {"id", "time", "duration_s", "finish", "prompt_tokens", "reused", "output_tokens", "prompt_ms", "decode_ms", "first_engine_token_s"})
        self.assertEqual((recent[0]["output_tokens"], recent[0]["reused"]), (7, None))

    def test_only_known_fields_go_out_and_names_are_clean(self):
        s = telemetry_snapshot({"secret": "private", "live": {"slots": [{"slot": 0, "state": "idle", "prompt": "private"}]},
                                "requests": [{"id": "r1", "finish": "stop", "input": "private"}]}, {"model": "\x1b[2Jmodel" + "x" * 200, "service": 7})
        self.assertNotIn("private", json.dumps(s))
        self.assertEqual((s["model"]["id"][:7], len(s["model"]["id"]), s["instance"]["server"]), (" [2Jmod", 120, None))
        self.assertEqual((s["schema_version"], s["source"]), (1, "server-v1"))


if __name__ == "__main__":
    unittest.main()
