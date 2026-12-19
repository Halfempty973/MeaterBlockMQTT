#!/usr/bin/env python3
"""Print UDP payloads from a classic pcap capture (MEATER Link, port 7878).

No extra dependencies: reads Ethernet/IPv4/UDP with the standard library.

    python3 tools/pcap_payloads.py /tmp/meater-link.pcap > /tmp/meater-hex.txt
"""

from __future__ import annotations

import argparse
import struct
import sys


def payloads(path: str, port: int = 7878):
    with open(path, "rb") as handle:
        header = handle.read(24)
        if len(header) < 24:
            raise ValueError("not a pcap file")

        magic = header[:4]
        if magic == b"\xd4\xc3\xb2\xa1":
            endian = "<"
        elif magic == b"\xa1\xb2\xc3\xd4":
            endian = ">"
        else:
            raise ValueError(f"unsupported pcap magic: {magic.hex()}")

        link_type = struct.unpack(endian + "I", header[20:24])[0]
        if link_type != 1:
            raise ValueError(f"expected Ethernet linktype 1, got {link_type}")

        while True:
            record = handle.read(16)
            if len(record) < 16:
                return
            _, _, incl_len, _ = struct.unpack(endian + "IIII", record)
            frame = handle.read(incl_len)
            if len(frame) < incl_len or len(frame) < 14 + 20 + 8:
                return
            if struct.unpack("!H", frame[12:14])[0] != 0x0800:
                continue

            ip = frame[14:]
            ihl = (ip[0] & 0x0F) * 4
            if len(ip) < ihl + 8 or ip[9] != 17:  # UDP
                continue

            udp = ip[ihl:]
            src_port, dst_port, length, _ = struct.unpack("!HHHH", udp[:8])
            if port not in (src_port, dst_port):
                continue
            payload = udp[8:length]
            if payload:
                yield src_port, dst_port, payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcap")
    parser.add_argument("--port", type=int, default=7878)
    args = parser.parse_args()

    count = 0
    for src, dst, payload in payloads(args.pcap, args.port):
        print(f"# udp {src} -> {dst} ({len(payload)} bytes)")
        print(payload.hex())
        count += 1

    if not count:
        print("No MEATER Link packets found", file=sys.stderr)


if __name__ == "__main__":
    main()
