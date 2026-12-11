# Daemon integration boundary

The checked-in daemon entry point is intentionally a buildable scaffold, not the complete serial/WebSocket daemon described in UNIFIED_CODEBASE.md. Thermal conversion and MBTiles access are implemented as library modules with unit tests.

## Thermal print integration
In the eventual PRINT handler, resolve the authorized blob, call `cb_daemon::esc_pos::format_thermal_bitmap(&bytes)`, then write the returned ESC/POS bytes to the selected printer. Do not accept arbitrary client-provided filesystem paths.

## MBTiles integration
Call `cb_daemon::mbtiles::init_mbtiles("offline.mbtiles")` during startup. Add a bounded `GET /tiles/{z}/{x}/{y}` route before the PWA fallback, return 404 for invalid/missing tiles, set Content-Length and Connection: close, and detect PNG/JPEG/WebP from the tile bytes. This HTTP route is not yet wired into a server in this scaffold.

## Protocol boundary
The router registers KIND.GAME = 0x11. The PWA implementation and transport frame integration are tracked separately; Pong snapshots should be restricted to low-latency transports, not LoRa.
