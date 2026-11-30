#!/usr/bin/env python3
"""Build-verification tests for the STM32 RTOS branch and laptop simulator."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "build/tests/bvt.txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-only", action="store_true", help="skip cross-compiling the STM32 images")
    options = parser.parse_args()
    python = sys.executable
    gates = [
        ("native algorithms", ["pio", "test", "-e", "native"]),
        ("native LVGL UI", ["pio", "test", "-e", "native_ui"]),
        ("main screen layout", [python, "scripts/test_ui_screens.py"]),
        ("virtual instrument", [python, "scripts/simulate.py", "--test"]),
        ("FreeRTOS POSIX scheduler", [python, "scripts/test_rtos_host.py"]),
    ]
    if not options.host_only:
        gates.append(("STM32 images", ["pio", "run", "-e", "firmware_rtos", "-e", "zt706s_firmware_rtos"]))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    for name, command in gates:
        print(f"Running {name}...", flush=True)
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        results.append(f"{'PASS' if result.returncode == 0 else 'FAIL'}  {name}\n")
        if result.returncode:
            REPORT.write_text("".join(results) + "\n" + result.stdout)
            print(result.stdout[-6000:])
            print(f"Failed; details: {REPORT}", file=sys.stderr)
            return 1
    REPORT.write_text("".join(results))
    print("".join(results), end="")
    print(f"Summary: {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
