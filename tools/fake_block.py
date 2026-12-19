#!/usr/bin/env python3
"""Build a synthetic MEATER Block packet with four probes.

Useful to check the decoder and the MQTT topics without owning a Block:

    python3 tools/fake_block.py                 # print protobuf hex
    python3 tools/fake_block.py --send          # send once to localhost:7878
    python3 tools/fake_block.py --send --repeat # keep sending every 2 s
"""

from __future__ import annotations

import argparse
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protobuf import meater_block_v2_pb2 as pb

PROBE_MACS = [0x1122334455660001 + i for i in range(4)]
PROBE_NUMBERS = [1, 2, 3, 4]


def build_packet(scale: str = "C") -> bytes:
    """Return a MeaterLink UDP payload with four connected probes."""
    link = pb.MeaterLink()
    link.device.part1 = 21578
    link.device.part2 = 12
    link.device.device_type = 2  # Block
    link.device.inc = 1
    link.device.device_mac = 0xAABBCCDDEEFF

    part3 = link.linkData.part3
    part3.blockInfo.power = 66  # USB power

    # batteryInfo[0] is the Block itself, then one entry per probe.
    block_battery = part3.batteryInfo.add()
    block_battery.battery = 100

    for number, mac in zip(PROBE_NUMBERS, PROBE_MACS):
        short = part3.blockInfo.block_mac.add()
        short.probe_mac = mac
        short.probe_id = number

        battery = part3.batteryInfo.add()
        battery.battery = 91 + number - 1

        part3.versions.append(f"v1.0.5_{number}")

        probe = part3.probe.add()
        probe.probe_mac = mac
        probe.current_temps.m_temp_raw = round(60.0 * 64)
        probe.current_temps.a_temp_raw = round(180.0 * 64)
        probe.current_temps.est_time_rem_raw = 600  # ~5 min
        probe.part3.cook_stage = 2
        probe.part3.targ_temp_raw = round(65.0 * 64)
        probe.part3.meat_type_int = 3

    return link.SerializeToString()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send", action="store_true", help="send to localhost:7878")
    parser.add_argument("--repeat", action="store_true", help="keep sending every 2 s")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7878)
    args = parser.parse_args()

    payload = build_packet()
    print(f"packet ({len(payload)} bytes): {payload.hex()}")

    if not args.send:
        return

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    while True:
        sock.sendto(payload, (args.host, args.port))
        print(f"sent to {args.host}:{args.port}")
        if not args.repeat:
            break
        time.sleep(2)


if __name__ == "__main__":
    main()
