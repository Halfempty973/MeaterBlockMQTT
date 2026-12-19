#!/usr/bin/env python3
"""Checks that a Block packet with four probes decodes to topics 1..4."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from protobuf import meater_block_v2_pb2 as pb

from meater_decode import decode_probes
from tools.fake_block import build_packet

MEAT_TABLE = ast.literal_eval((ROOT / "meat_table.txt").read_text())


def main() -> None:
    link = pb.MeaterLink()
    link.ParseFromString(build_packet())
    part3 = link.linkData.part3

    decoded = decode_probes(part3, "C", MEAT_TABLE)

    assert sorted(decoded) == [1, 2, 3, 4], decoded.keys()
    for number in range(1, 5):
        probe = decoded[number]
        assert probe["batt"] == 90 + number, probe
        assert probe["m_temp"] == 60, probe
        assert probe["a_temp"] == 180, probe
        assert probe["targ_temp"] == 65, probe
        assert probe["cook_name"] == "Sirloin Steak", probe
        assert probe["est_time_rem"] == 5, probe

    print("OK: 4 probes decoded as 1..4 with correct batteries and °C values")


if __name__ == "__main__":
    main()
