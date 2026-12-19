"""Pure decoding helpers for MEATER Link (MEATER Block) UDP packets.

Keeping this separate from the MQTT/socket loop makes the four-probe mapping
testable without a Block, a broker or network access.
"""

from __future__ import annotations

import math
from typing import Any

NUMBER_OF_PROBES = 4


def to_celsius(value: int) -> float:
    """Probe temperatures arrive in 1/64 °C steps."""
    return float(value) / 64.0


def to_fahrenheit(value: int) -> float:
    return to_celsius(value) * 9.0 / 5.0 + 32.0


def to_scale(value: int, scale: str = "C") -> float:
    return to_fahrenheit(value) if scale.upper() == "F" else to_celsius(value)


def time_rem_in_min(value: int) -> int:
    return math.ceil(value / (2 * 60))


def mac_to_hex(value: int) -> str:
    """Normalise a protobuf fixed64 MAC to the form used in the Block packet."""
    return f"{int(value):016x}"


def probe_numbers(part3: Any) -> dict[str, int]:
    """Map probe MAC -> probe number using the Block's own probe list."""
    by_mac: dict[str, int] = {}
    if part3.HasField("blockInfo"):
        for short in part3.blockInfo.block_mac:
            if short.HasField("probe_mac") and short.HasField("probe_id"):
                by_mac[mac_to_hex(short.probe_mac)] = int(short.probe_id)
    return by_mac


def version_numbers(part3: Any) -> list[int]:
    """Fallback numbers from strings like 'v1.0.5_2'."""
    numbers: list[int] = []
    for version in part3.versions:
        try:
            numbers.append(int(version.rsplit("_", 1)[1]))
        except (IndexError, ValueError):
            continue
    return numbers


def number_for_probe(
    probe: Any, index: int, by_mac: dict[str, int], versions: list[int]
) -> int:
    """Return the stable 1..4 number for a probe, preferring the Block's MAC map."""
    if probe.HasField("probe_mac"):
        found = by_mac.get(mac_to_hex(probe.probe_mac))
        if found is not None:
            return found
    if index < len(versions):
        return versions[index]
    return index + 1


def battery_for_probe(probe: Any, index: int, part3: Any) -> int | None:
    """Battery belongs to the probe, not to the Block.

    batteryInfo[0] is the Block itself, so probe 1 is at index 1.  Some firmware
    versions also expose a battery on the probe itself; use that as fallback.
    """
    batteries = list(part3.batteryInfo)
    battery_index = index + 1
    if battery_index < len(batteries) and batteries[battery_index].HasField("battery"):
        return int(batteries[battery_index].battery)
    if probe.HasField("part3") and probe.part3.HasField("battery"):
        return int(probe.part3.battery)
    return None


def probe_data(
    probe: Any,
    battery: int | None,
    scale: str = "C",
    meat_table: dict[int, str] | None = None,
) -> dict[str, Any]:
    """Decode one Probe message into the values we publish over MQTT."""
    parts = probe.part3 if probe.HasField("part3") else None
    temps = probe.current_temps if probe.HasField("current_temps") else None

    cook_stage = (
        int(parts.cook_stage)
        if parts is not None and parts.HasField("cook_stage")
        else 0
    )

    result: dict[str, Any] = {
        "batt": battery,
        "cooking": "0" + str(cook_stage),
        "m_temp": 0,
        "a_temp": 0,
        "est_time_rem": 0,
        "targ_temp": 0,
        "cook_name": "",
        "meat_type": "",
    }

    if temps is not None and temps.HasField("m_temp_raw"):
        result["m_temp"] = math.floor(to_scale(temps.m_temp_raw, scale))
    if temps is not None and temps.HasField("a_temp_raw"):
        result["a_temp"] = math.floor(to_scale(temps.a_temp_raw, scale))
    if temps is not None and temps.HasField("est_time_rem_raw"):
        result["est_time_rem"] = time_rem_in_min(temps.est_time_rem_raw)

    if cook_stage and parts is not None:
        if parts.HasField("targ_temp_raw"):
            result["targ_temp"] = math.floor(to_scale(parts.targ_temp_raw, scale))
        if parts.HasField("meat_type_int"):
            meat_type = int(parts.meat_type_int)
            result["meat_type"] = str(meat_type)
            result["cook_name"] = (meat_table or {}).get(meat_type, str(meat_type))
        if parts.HasField("cook_name") and parts.cook_name:
            result["cook_name"] = parts.cook_name

    return result


def decode_probes(
    part3: Any, scale: str = "C", meat_table: dict[int, str] | None = None
) -> dict[int, dict[str, Any]]:
    """Decode all probes in a LinkData.part3 message, keyed by stable probe number."""
    by_mac = probe_numbers(part3)
    versions = version_numbers(part3)

    decoded: dict[int, dict[str, Any]] = {}
    for index, probe in enumerate(part3.probe):
        number = number_for_probe(probe, index, by_mac, versions)
        decoded[number] = probe_data(
            probe, battery_for_probe(probe, index, part3), scale, meat_table
        )
    return decoded
