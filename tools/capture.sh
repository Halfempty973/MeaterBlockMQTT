#!/usr/bin/env bash
# Capture MEATER Link UDP packets from a MEATER Block on the local network.
# Run on any Linux host in the same LAN (e.g. the HA host), then stop with Ctrl+C.
set -euo pipefail

IFACE="${1:-any}"
OUT="${2:-/tmp/meater-link.pcap}"

echo "Capturing UDP 7878 on ${IFACE} -> ${OUT} (Ctrl+C to stop)"
exec tcpdump -i "${IFACE}" -s0 -w "${OUT}" 'udp port 7878'
