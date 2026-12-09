import json
import unittest
from scripts.netdata_live_mcp_lab import normalize_query_result, transport
from rp13e_telemetry import QUALITY_MISSING, QUALITY_VALID

class NetdataMCPNormalizationTests(unittest.TestCase):
    def test_actual_netdata_query_metrics_content_shape(self):
        response = {
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "result": {
                        "labels": ["time", "user", "system"],
                        "point_schema": {"value": 0, "anomaly_rate_percent": 1,
                                         "point_annotations_bitmap": 2},
                        "data": [
                            ["2026-12-09T23:52:57Z", [11.586902, 0, 0], [6.297229, 0, 0]],
                            ["2026-12-09T23:52:55Z", [7.304786, 0, 0], [4.030227, 0, 0]],
                            ["2026-12-09T23:52:53Z", [5.063291, 0, 0], [2.025316, 0, 0]],
                            ["2026-12-09T23:52:51Z", [None, 0, 1], [None, 0, 1]],
                            ["2026-12-09T23:52:49Z", [None, 0, 1], [None, 0, 1]]
                        ],
                        "db": {"dimensions": {"ids": ["user", "system"],
                                               "units": ["percentage", "percentage"]}}
                    }
                })
            }]
        }
        observations = normalize_query_result(response, "test-node-guid")
        self.assertEqual(len(observations), 10)
        self.assertEqual(observations[0]["metric"], "system.cpu.user")
        self.assertEqual(observations[0]["value"], "11.586902")
        self.assertEqual(observations[0]["unit"], "%")
        self.assertTrue(observations[-1]["quality"] & QUALITY_MISSING)
        self.assertIsNone(observations[-1]["value"])
        report = transport(observations)
        self.assertTrue(report["round_trip_exact"])
        self.assertEqual(report["wire_frames"], 10)
        self.assertEqual(report["wire_bytes"], 190)

if __name__ == "__main__":
    unittest.main(verbosity=2)
