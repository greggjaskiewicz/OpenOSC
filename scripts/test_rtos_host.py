#!/usr/bin/env python3
"""Build and run the upstream FreeRTOS POSIX port on this laptop."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "vendor/freertos"
PORT = KERNEL / "portable/ThirdParty/GCC/Posix"
OUTPUT = ROOT / "build/tests/rtos_host"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    binary = OUTPUT / "rtos_host"
    command = ["cc", "-std=c11", "-O1", "-g", "-pthread",
               f"-I{ROOT / 'test/rtos_host'}", f"-I{KERNEL / 'include'}", f"-I{PORT}",
               str(KERNEL / "tasks.c"), str(KERNEL / "list.c"), str(PORT / "port.c"),
               str(PORT / "utils/wait_for_event.c"), str(ROOT / "test/rtos_host/main.c"),
               "-o", str(binary)]
    subprocess.run(command, cwd=ROOT, check=True)
    subprocess.run([str(binary)], cwd=ROOT, check=True, timeout=10)


if __name__ == "__main__":
    main()
