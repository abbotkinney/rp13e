#!/usr/bin/env python3
"""Send one experimental telemetry frame to an RP13E machine runtime."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine_runtime import load_config, send_frame

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, help="sender machine JSON configuration")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=9130)
    parser.add_argument("--metric-id", type=int, default=1)
    parser.add_argument("--value", required=True)
    parser.add_argument("--timestamp-offset-s", type=int, default=0)
    parser.add_argument("--counter", type=int, required=True)
    args = parser.parse_args()
    _, profile, peer = load_config(args.config)
    result = send_frame(args.host, args.port, profile, peer.key,
        args.metric_id, args.value, args.timestamp_offset_s, args.counter)
    print(result)
    if result.get("type") != "ack" or not result.get("accepted"):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
