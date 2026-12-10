#!/usr/bin/env python3
"""Verify that the container-to-container LWeb exchange was durably recorded."""
import json
import sys
import time
import urllib.request

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:9132/status"
deadline = time.time() + 15
last = None
while time.time() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            last = json.load(response)
        if last.get("persisted_events", 0) >= 1:
            record = last.get("last_received") or {}
            assert record.get("sender_id") == 1001, record
            assert record.get("metric") == "system.cpu.user", record
            assert record.get("value") == "12.34", record
            print(json.dumps({"verified": True, "runtime": last["runtime"],
                              "peer": last["peer"], "record": record}, indent=2))
            raise SystemExit(0)
    except Exception as exc:
        if isinstance(exc, AssertionError):
            raise
        time.sleep(0.5)
raise SystemExit("LWeb receiver did not persist the expected frame: " + repr(last))
