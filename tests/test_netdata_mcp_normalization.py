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

    def test_summary_average_is_labeled_and_marked_estimated_when_points_are_missing(self):
        response = {"content": [{"type": "text", "text": json.dumps({
            "result": {"labels": ["time", "user"], "data": [
                ["2026-12-09T23:52:57Z", [None, 0, 1]]
            ]},
            "view": {"before": "2026-12-09T23:52:58Z",
                "dimensions": {"ids": ["user"], "units": ["percentage"],
                    "statistics": {"avg": [3.25], "anomaly_rate_percent": [0]}}}
        })}]}
        observations = normalize_query_result(response, "test-node-guid")
        self.assertEqual(len(observations), 2)
        average = observations[-1]
        self.assertEqual(average["metric"], "system.cpu.user.avg")
        self.assertEqual(average["value"], "3.25")
        self.assertTrue(average["quality"] & 8)  # QUALITY_ESTIMATED
        self.assertEqual(average["source_aggregation"], "window-average")
        self.assertTrue(transport(observations)["round_trip_exact"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
