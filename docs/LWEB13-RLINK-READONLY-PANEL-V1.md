# LWeb13 read-only R-LINK panel

This is a mountable browser component for the LWeb13 index. It consumes the
R-LINK collector's read-only snapshot and Server-Sent Events endpoints through
a same-origin reverse proxy. It does not replace the LWeb13 RP13 WebSocket or
the separate 13-byte RP13 data path.

## Mount

Serve `lweb13-rlink-panel.mjs` from the LWeb13 static asset origin and proxy
`/rlink/*` to the R-LINK collector root. Then add this to the LWeb13 index:

```html
<script type="module" src="/assets/lweb13-rlink-panel.mjs"></script>
<rlink-readonly-panel api-base="/rlink"></rlink-readonly-panel>
```

The component requests only:
- `GET /rlink/api/v1/snapshot`
- `GET /rlink/api/v1/events` (SSE)

No credentials are embedded in the browser. The panel is display-only: no
message submission, channel join, enrollment, key management, or radio action
is present. It uses same-origin cookies only if the host's reverse proxy
requires them; the collector's public read endpoints themselves do not require
a browser bearer token.

## Display semantics

- A gateway-reported peer is displayed as **Observed** unless an explicit
  enrollment record is present and the node is not marked `observed`.
- Missing trust fields fail closed. The UI never upgrades an observation to
  enrolled, qualified, or authorized based on gateway presence, RTile, traffic,
  or transport health.
- Gateway online/offline is shown only when the snapshot includes both an
  explicit `online: true/false` and a numeric `updated_epoch` heartbeat;
  otherwise the state is Unknown. This prevents a collector default from
  being mistaken for a real gateway heartbeat.
- RTile and regional capacity are labeled as observational metadata. They do
  not represent people, verified infrastructure, or available service.
- Events display metadata only; payload previews are not rendered.

## API and deployment boundaries

The default base is `/rlink`. Set `api-base` to another same-origin prefix
if the proxy uses a different mount. Do not point this component directly at a
cross-origin collector unless an explicit CORS and credential policy has been
reviewed. Do not expose operator/gateway credentials to the page.

The current `abbotkinney/lweb` repository contains only a README and no
LWeb13 index file. Therefore this PR delivers the tested embeddable panel and
mount instructions, but does not claim the actual LWeb13 index has been
modified. Mounting it requires the authoritative index path/repository to be
available.

The repository CI workflow runs the panel tests on the PR head alongside the R-LINK checks. A passing panel test does not certify a live LWeb13 deployment or a production collector.

## Local test

```sh
node --test rlink/ui/test_lweb13_rlink_panel.mjs
```
