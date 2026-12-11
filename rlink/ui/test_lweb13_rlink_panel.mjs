import test from "node:test";
import assert from "node:assert/strict";
import { summarizeSnapshot, trustLabels } from "./lweb13-rlink-panel.mjs";

test("gateway-reported nodes remain observations, never enrolled or authorized", () => {
  const labels = trustLabels({ node_id: "n1", discovery_state: "observed", enrolled: false, qualified: false, authorized: false });
  assert.deepEqual(labels, ["Observed", "Not enrolled", "Not qualified", "Not authorized"]);
});

test("missing trust fields fail closed as observed", () => {
  assert.deepEqual(trustLabels({ node_id: "n2" }), ["Observed", "Not enrolled", "Not qualified", "Not authorized"]);
});

test("only explicitly enrolled and authorized records count as such", () => {
  const summary = summarizeSnapshot({
    nodes: [
      { node_id: "a", discovery_state: "observed", enrolled: true, authorized: true },
      { node_id: "b", discovery_state: "enrolled", enrolled: true, qualified: true, authorized: true },
      { node_id: "c", enrolled: true, authorized: false },
    ],
    gateways: [{ online: true }, { online: false }, {}, { online: true, updated_epoch: 1796950000 }, { online: false, updated_epoch: 1796950000 }],
    recent_events: [{ event_id: "e1" }],
    regional_capacity: { observed_nodes: 2 },
  });
  assert.equal(summary.nodeCount, 3);
  assert.equal(summary.observed, 1);
  assert.equal(summary.enrolled, 2);
  assert.equal(summary.authorized, 1);
  assert.equal(summary.onlineGateways, 1);
  assert.equal(summary.offlineGateways, 1);
  assert.equal(summary.unknownGateways, 3);
  assert.equal(summary.eventCount, 1);
  assert.equal(summary.capacity.observed_nodes, 2);
});

test("malformed snapshot shapes produce safe empty summary", () => {
  const summary = summarizeSnapshot({ nodes: null, gateways: {}, recent_events: "bad" });
  assert.equal(summary.nodeCount, 0);
  assert.equal(summary.gatewayCount, 0);
  assert.equal(summary.eventCount, 0);
});
