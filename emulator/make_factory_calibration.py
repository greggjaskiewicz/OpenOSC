#!/usr/bin/env python3
"""Create a synthetic factory record for Renode from OpenOSC's nominal values.

This file is for emulation only. It is not a measured calibration and must not
be flashed to a physical instrument.
"""
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
header = (ROOT / "include/openosc/calibration/scope_calibration.hpp").read_text()
data_header = (ROOT / "include/openosc/calibration/data.hpp").read_text()

row_match = re.search(r"NominalRow\[.*?\]\s*=\s*\{([^}]+)\}", header)
gain_match = re.search(r"DefaultGainWord\s*=\s*(\d+)", data_header)
interleave_match = re.search(r"NominalInterleave\s*=\s*([-+\d.]+)f", header)
if not all((row_match, gain_match, interleave_match)):
    raise SystemExit("Firmware nominal calibration constants changed; inspect the record")
row = [int(x.strip()) for x in row_match.group(1).split(",")]
if len(row) != 7 or any(not 0 <= value <= 9999 for value in row):
    raise SystemExit("Invalid nominal offset row")
gain = int(gain_match.group(1))
if not 100 <= gain <= 199:
    raise SystemExit("Nominal gain outside the factory record's supported band")


def crc16(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
    return crc


offsets = row * (2 * 12)  # Both channels, every range, including duplicate row 11.
body = struct.pack("<168H2Hf", *offsets, gain, gain, float(interleave_match.group(1)))
assert len(body) == 344
record = body + struct.pack("<H", crc16(body))
assert len(record) == 346

destination = ROOT / "build/emulator/factory_calibration.bin"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_bytes(record)
print(f"{destination} (CRC 0x{crc16(body):04X}, nominal synthetic record)")
