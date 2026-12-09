# RP-13E Android-facing local index and Meshtastic bridge

## What this milestone provides

- Responsive browser dashboard intended for Android Chrome and desktop browsers.
- Read-only JSON endpoints: `/api/health`, `/api/status`, `/api/nodes`, `/api/events`.
- Optional Meshtastic Python client attachment over a host serial connection.
- RP-13E x256 receive authentication through the existing peer-provisioned adapter.
- RPRL and RPFS schema inspectors.

The dashboard is a browser client, not a native Android APK and does not directly own Android USB host access. Run the Python service on a computer or Linux device that can access the Meshtastic radio, then open the service URL from Android. Android's Meshtastic app and a separate host process normally cannot share the same USB serial device simultaneously.

## Install and run dashboard-only mode

Python 3.10+:

```sh
python -m pip install meshtastic
python rp13e_dashboard.py
```

Open `http://127.0.0.1:8765/` on the same device. This mode displays the protocol index without claiming live radio data.

## Attach a Meshtastic radio

Close the Android Meshtastic app's USB connection before attaching the radio to a separate host. Then run:

```sh
python rp13e_dashboard.py --serial-port /dev/ttyACM0
```

Use the actual serial device path. Omit `--serial-port` to let the Meshtastic client auto-detect.

To view the dashboard on Android while the bridge runs on another device on the same trusted LAN:

```sh
python rp13e_dashboard.py --listen 0.0.0.0 --serial-port /dev/ttyACM0
```

Open `http://HOST_LAN_IP:8765/` on Android. Loopback is the default. LAN binding is an explicit opt-in and has no authentication; use only on a trusted private network and never expose it to the public internet.

## Peer provisioning

Without a peer file, node discovery can still be displayed, but no RP-13E envelope can authenticate. Supply a private JSON file with `--peers peers.json`. The required fields per peer are sender_id, psk_hex (64 hex characters), key_epoch, table_hash, dict_crc32, and allowed_ctx_sel. Optional fields are require_rp13e and last_rx_ctr.

Do not use published golden-vector keys in a real network. Keep the peer file out of Git and shared screenshots. The current reference replay counter is in-memory and is not production-safe across restart; durable atomic replay storage remains necessary.

## API and safety boundary

- `GET /api/health`: process health.
- `GET /api/status`: connection, nodes, counters, last error, recent events.
- `GET /api/nodes`: current node records exposed by the Meshtastic Python client.
- `GET /api/events`: recent dashboard events.
- All POST requests return HTTP 405. Packet transmission and radio configuration endpoints are intentionally absent.

## Tests

```sh
python -m unittest discover -s tests -p 'test_dashboard.py' -v
```

## Explicit limitations

This is a host-side read-only bridge/dashboard, not a native Android app, firmware port, live radio validation, or production security boundary. RPRL/RPFS panels show schema definitions; binary table loading/editing is not enabled. Existing Meshtastic nodes do not parse RP-13E payloads unless they run compatible software.