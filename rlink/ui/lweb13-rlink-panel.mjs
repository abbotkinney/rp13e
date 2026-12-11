/**
 * LWeb13 read-only R-LINK panel.
 *
 * Mount with:
 *   <script type="module" src="/rlink/lweb13-rlink-panel.mjs"></script>
 *   <rlink-readonly-panel api-base="/rlink"></rlink-readonly-panel>
 *
 * The panel performs GET requests only. It never submits messages, joins
 * channels, enrolls nodes, or invokes radio operations.
 */

export function trustLabels(node = {}) {
  const observed = node.discovery_state === "observed" || node.enrolled !== true;
  if (observed) return ["Observed", "Not enrolled", "Not qualified", "Not authorized"];
  return [
    "Enrolled",
    node.qualified === true ? "Qualified" : "Not qualified",
    node.authorized === true ? "Authorized" : "Not authorized",
  ];
}

export function summarizeSnapshot(snapshot = {}) {
  const nodes = Array.isArray(snapshot.nodes) ? snapshot.nodes : [];
  const gateways = Array.isArray(snapshot.gateways) ? snapshot.gateways : [];
  const events = Array.isArray(snapshot.recent_events) ? snapshot.recent_events : [];
  const observed = nodes.filter((node) => node.discovery_state === "observed" || node.enrolled !== true).length;
  const enrolled = nodes.filter((node) => node.enrolled === true && node.discovery_state !== "observed").length;
  const authorized = nodes.filter((node) => node.enrolled === true && node.authorized === true && node.discovery_state !== "observed").length;
  const hasHeartbeat = (gateway) => Number.isFinite(gateway.updated_epoch);
  const online = gateways.filter((gateway) => hasHeartbeat(gateway) && gateway.online === true).length;
  const offline = gateways.filter((gateway) => hasHeartbeat(gateway) && gateway.online === false).length;
  return {
    nodeCount: nodes.length,
    observed,
    enrolled,
    authorized,
    gatewayCount: gateways.length,
    onlineGateways: online,
    offlineGateways: offline,
    unknownGateways: gateways.length - online - offline,
    eventCount: events.length,
    capacity: snapshot.regional_capacity ?? null,
  };
}

const STYLE = `
:host{display:block;color:#e8f1ff;font:14px/1.45 system-ui,sans-serif}
*{box-sizing:border-box}.panel{background:#0c1422;border:1px solid #29415e;border-radius:14px;padding:16px}
header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
h2{font-size:16px;margin:0;color:#dff7ff}.hint,.muted{color:#9aadc5;font-size:12px}
.state{border:1px solid #49617e;border-radius:999px;padding:4px 9px;font-size:11px;color:#b9cce3}
.state.live{border-color:#32785f;color:#9af0c3}.state.off{border-color:#8a6538;color:#ffd18d}
.metrics{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin:14px 0}
.metric{background:#111f32;border:1px solid #263b57;border-radius:10px;padding:10px;min-width:0}
.metric strong{display:block;font-size:22px;color:#83e9ef}.metric span{font-size:11px;color:#9aadc5}
section{margin-top:14px}h3{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#c8d8ed;margin:0 0 8px}
.table-wrap{overflow:auto;max-height:320px;border:1px solid #263b57;border-radius:9px}
table{width:100%;border-collapse:collapse;font-size:12px;min-width:650px}
th,td{text-align:left;padding:8px;border-bottom:1px solid #26364d;vertical-align:top}
th{position:sticky;top:0;background:#111f32;color:#9aadc5}
.tag{display:inline-block;border:1px solid #405775;border-radius:99px;padding:2px 6px;margin:1px 3px 1px 0;font-size:10px;color:#c5d6eb}
.tag.observed{border-color:#856b3e;color:#ffd18d}.tag.authorized{border-color:#32785f;color:#9af0c3}
.empty{padding:14px;color:#9aadc5;text-align:center}
.footer{margin-top:12px;color:#91a5c2;font-size:11px}
@media(max-width:760px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.metric:last-child{grid-column:span 2}}
`;

function cell(doc, value) {
  const td = doc.createElement("td");
  td.textContent = value == null || value === "" ? "—" : String(value);
  return td;
}
function addRow(doc, body, values) {
  const tr = doc.createElement("tr");
  for (const value of values) tr.append(cell(doc, value));
  body.append(tr);
}
function timeLabel(value) {
  if (value == null) return "—";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

const HTMLElementBase = typeof HTMLElement === "undefined" ? class {} : HTMLElement;

export class RLinkReadonlyPanel extends HTMLElementBase {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.snapshot = null;
    this.source = null;
    this.loading = false;
  }

  connectedCallback() {
    this.renderShell();
    this.refresh();
    this.connectEvents();
  }

  disconnectedCallback() {
    if (this.source) this.source.close();
    this.source = null;
  }

  get apiBase() {
    const raw = this.getAttribute("api-base") || "/rlink";
    return raw.replace(/\/$/, "");
  }

  renderShell() {
    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <div class="panel" role="region" aria-label="Read-only R-LINK network status">
        <header><div><h2>R-LINK network observations</h2><div class="hint">Read-only · gateway-reported data · no radio controls</div></div><span id="connection" class="state off" role="status">Connecting…</span></header>
        <div class="metrics" aria-live="polite">
          <div class="metric"><strong id="nodes">—</strong><span>Discovered nodes</span></div>
          <div class="metric"><strong id="observed">—</strong><span>Observed only</span></div>
          <div class="metric"><strong id="enrolled">—</strong><span>Enrolled</span></div>
          <div class="metric"><strong id="authorized">—</strong><span>Authorized</span></div>
          <div class="metric"><strong id="gateways">—</strong><span>Online gateways</span></div>
        </div>
        <section><h3>Node trust state</h3><div class="table-wrap"><table><thead><tr><th>Node</th><th>Transport</th><th>Gateway</th><th>Locality</th><th>RTile</th><th>Trust classification</th></tr></thead><tbody id="node-rows"><tr><td colspan="6" class="empty">Waiting for snapshot…</td></tr></tbody></table></div></section>
        <section><h3>Transport health</h3><div class="table-wrap"><table><thead><tr><th>Gateway</th><th>Transport</th><th>Overlay</th><th>State</th><th>Last update</th></tr></thead><tbody id="gateway-rows"><tr><td colspan="5" class="empty">Waiting for gateway health…</td></tr></tbody></table></div></section>
        <section><h3>Recent observations</h3><div class="table-wrap"><table><thead><tr><th>Observed at</th><th>Transport</th><th>Node</th><th>Channel</th><th>Direction</th><th>Delivery state</th></tr></thead><tbody id="event-rows"><tr><td colspan="6" class="empty">No events yet.</td></tr></tbody></table></div></section>
        <div id="capacity" class="footer">Regional capacity: no snapshot yet.</div>
        <div id="updated" class="footer">No snapshot loaded.</div>
      </div>`;
  }

  setText(id, value) {
    const node = this.shadowRoot.getElementById(id);
    if (node) node.textContent = value == null ? "—" : String(value);
  }

  async refresh() {
    if (this.loading) return;
    this.loading = true;
    try {
      const response = await fetch(this.apiBase + "/api/v1/snapshot", {
        method: "GET", headers: { Accept: "application/json" }, cache: "no-store",
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("Snapshot HTTP " + response.status);
      this.snapshot = await response.json();
      this.renderSnapshot();
      this.setConnection(true, "Snapshot received");
    } catch (error) {
      this.setConnection(false, "Snapshot unavailable");
      this.setText("updated", error instanceof Error ? error.message : "Snapshot unavailable");
    } finally {
      this.loading = false;
    }
  }

  connectEvents() {
    if (typeof EventSource === "undefined") {
      this.setConnection(false, "Live events unsupported");
      return;
    }
    this.source = new EventSource(this.apiBase + "/api/v1/events", { withCredentials: true });
    this.source.onopen = () => this.setConnection(true, "Live events connected");
    this.source.onerror = () => this.setConnection(false, "Reconnecting to events");
    this.source.onmessage = (message) => {
      try {
        const envelope = JSON.parse(message.data);
        if (envelope && envelope.type === "traffic" && envelope.event) {
          this.prependEvent(envelope.event);
          this.refresh();
        }
      } catch {
        // Ignore malformed event data; the next snapshot remains authoritative.
      }
    };
  }

  setConnection(online, label) {
    const el = this.shadowRoot.getElementById("connection");
    if (!el) return;
    el.textContent = label;
    el.className = "state " + (online ? "live" : "off");
  }

  renderSnapshot() {
    const s = this.snapshot || {};
    const summary = summarizeSnapshot(s);
    this.setText("nodes", summary.nodeCount);
    this.setText("observed", summary.observed);
    this.setText("enrolled", summary.enrolled);
    this.setText("authorized", summary.authorized);
    this.setText("gateways", summary.onlineGateways + " / " + summary.gatewayCount);
    this.renderNodes(Array.isArray(s.nodes) ? s.nodes : []);
    this.renderGateways(Array.isArray(s.gateways) ? s.gateways : []);
    this.renderEvents(Array.isArray(s.recent_events) ? s.recent_events : []);
    const capacity = summary.capacity;
    this.setText("capacity", capacity
      ? "Regional capacity is observational only · " + (capacity.observed_nodes ?? summary.observed) + " observed nodes · no population or availability inference"
      : "Regional capacity: no RTile observations reported.");
    this.setText("updated", "Snapshot generated: " + timeLabel(s.generated_at));
  }

  renderNodes(nodes) {
    const body = this.shadowRoot.getElementById("node-rows");
    body.replaceChildren();
    if (!nodes.length) return this.empty(body, 6, "No discovered nodes reported.");
    for (const node of nodes) {
      const labels = trustLabels(node);
      const r = node.rtile ? [node.rtile.region_id, node.rtile.tile_hex, node.rtile.precision].filter(Boolean).join(" · ") : "—";
      const tr = this.shadowRoot.ownerDocument.createElement("tr");
      [node.label || node.node_id, node.transport, node.gateway_label || node.gateway_id, node.locality, r].forEach(v => tr.append(cell(this.shadowRoot.ownerDocument, v)));
      const td = this.shadowRoot.ownerDocument.createElement("td");
      for (const label of labels) {
        const tag = this.shadowRoot.ownerDocument.createElement("span");
        tag.className = "tag" + (label === "Observed" ? " observed" : label === "Authorized" ? " authorized" : "");
        tag.textContent = label;
        td.append(tag);
      }
      tr.append(td); body.append(tr);
    }
  }

  renderGateways(gateways) {
    const body = this.shadowRoot.getElementById("gateway-rows");
    body.replaceChildren();
    if (!gateways.length) return this.empty(body, 5, "No gateways reported.");
    for (const gateway of gateways) {
      addRow(this.shadowRoot.ownerDocument, body, [
        gateway.label || gateway.gateway_id, gateway.transport, gateway.overlay,
        Number.isFinite(gateway.updated_epoch) && gateway.online === true ? "Online" : Number.isFinite(gateway.updated_epoch) && gateway.online === false ? "Offline" : "Unknown",
        timeLabel(gateway.updated_epoch ?? gateway.updated_at),
      ]);
    }
  }

  renderEvents(events) {
    const body = this.shadowRoot.getElementById("event-rows");
    body.replaceChildren();
    if (!events.length) return this.empty(body, 6, "No events reported.");
    for (const event of events.slice(0, 30)) {
      addRow(this.shadowRoot.ownerDocument, body, [
        timeLabel(event.observed_at), event.transport, event.node_id, event.channel_label || event.channel_id,
        event.direction, event.delivery_state || "observed",
      ]);
    }
  }

  prependEvent(event) {
    if (!this.snapshot) this.snapshot = {};
    const current = Array.isArray(this.snapshot.recent_events) ? this.snapshot.recent_events : [];
    this.snapshot.recent_events = [event, ...current.filter(item => item.event_id !== event.event_id)].slice(0, 30);
    this.renderEvents(this.snapshot.recent_events);
  }

  empty(body, span, message) {
    const tr = this.shadowRoot.ownerDocument.createElement("tr");
    const td = this.shadowRoot.ownerDocument.createElement("td");
    td.colSpan = span; td.className = "empty"; td.textContent = message;
    tr.append(td); body.append(tr);
  }
}

if (typeof customElements !== "undefined" && !customElements.get("rlink-readonly-panel")) {
  customElements.define("rlink-readonly-panel", RLinkReadonlyPanel);
}
