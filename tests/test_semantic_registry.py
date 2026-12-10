import unittest
from rp13e_semantic_registry import CapabilityEvidence, SemanticRegistry, Triple, interview_report

class SemanticRegistryTests(unittest.TestCase):
    def setUp(self):
        self.rows=[Triple("agent:a","type","class:monitor"),
          Triple("agent:a","provides","service:metrics"),
          Triple("agent:b","provides","service:browser"),
          Triple("service:metrics","supports","tool:query"),
          Triple("tool:query","observes","metric:cpu")]
        self.registry=SemanticRegistry(self.rows)
    def test_three_indexes_cover_all_triple_patterns(self):
        patterns=[({},5),({"subject":"agent:a"},2),({"predicate":"provides"},2),
          ({"object":"service:metrics"},1),
          ({"subject":"agent:a","predicate":"provides"},1),
          ({"subject":"agent:a","object":"service:metrics"},1),
          ({"predicate":"supports","object":"tool:query"},1),
          ({"subject":"service:metrics","predicate":"supports","object":"tool:query"},1)]
        for query,count in patterns:
            with self.subTest(query=query): self.assertEqual(len(self.registry.match(**query)),count)
    def test_indexes_and_digest_are_deterministic(self):
        expected=set(self.rows)
        for index in (self.registry.spo,self.registry.pos,self.registry.osp):
            self.assertEqual(set(index),expected)
        self.assertEqual(self.registry.digest(),SemanticRegistry(reversed(self.rows)).digest())
    def test_verified_requires_evidence(self):
        with self.assertRaises(ValueError): CapabilityEvidence("m","c","verified")
    def test_netdata_interview_verifies_only_end_to_end_capability(self):
        payload={"tools":[{"name":"list_nodes"},{"name":"list_metrics"},{"name":"get_metrics_details"},
          {"name":"query_metrics"},{"name":"execute_function"}],
          "node_discovery":{"nodes":["node"]},"metric_tool":"query_metrics",
          "tool_invocations":[{"name":"list_metrics","status":"invoked"},
            {"name":"get_metrics_details","status":"invoked"}],
          "observations":[{"metric":"system.cpu.user","value":"1.25"}]}
        report=interview_report(payload,{"round_trip_exact":True})
        counts=report["capability_status_counts"]
        self.assertEqual(counts["advertised"],1)
        self.assertEqual(counts["invoked"],3)
        self.assertEqual(counts["verified"],1)
        self.assertEqual(len(report["reverse_lookup_examples"]["tools_for_service"]),5)
        self.assertEqual(report["reverse_lookup_examples"]["providers_for_metric"],
          ["urn:rp13e:machine:netdata-local-agent"])
    def test_failed_read_only_interview_is_not_counted_as_invoked(self):
        payload={"tools":[{"name":"list_metrics"},{"name":"query_metrics"}],
          "tool_invocations":[{"name":"list_metrics","status":"failed"}],
          "observations":[{"metric":"system.cpu.user"}],"metric_tool":"query_metrics"}
        report=interview_report(payload,{"round_trip_exact":False})
        self.assertEqual(report["capability_status_counts"]["failed"],1)
        self.assertEqual(report["capability_status_counts"]["invoked"],1)
        self.assertEqual(report["capability_status_counts"]["advertised"],0)

    def test_no_verification_without_receiver_evidence(self):
        payload={"tools":[{"name":"query_metrics"}],"observations":[{"metric":"system.cpu.user"}],
          "metric_tool":"query_metrics"}
        report=interview_report(payload,{"round_trip_exact":False})
        self.assertEqual(report["capability_status_counts"]["invoked"],1)
        self.assertEqual(report["capability_status_counts"]["verified"],0)

if __name__=="__main__": unittest.main(verbosity=2)
