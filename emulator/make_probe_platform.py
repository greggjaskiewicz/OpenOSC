#!/usr/bin/env python3
"""Generate a diagnostic Renode H7B0 approximation from Renode's H743 model.

The SPI4 RX DMA connection is temporarily omitted because Renode 1.17.1
throws in STM32DMA.Stream.PerformTransfer during NOR discovery. This is a
boot-probe workaround, not a usable NOR model or a complete device emulator.
"""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
renode = Path(subprocess.check_output(["brew", "--prefix", "renode"], text=True).strip())
source = renode / "libexec/platforms/cpus/stm32h7.repl"
platform = source.read_text()
needle = "    DMARecieve -> dmamux1@83\n"
if platform.count(needle) != 1:
    raise SystemExit("Renode's SPI4 DMA connection changed; inspect the platform before probing")
platform = platform.replace(needle, "")
platform += "\nnvic:\n    systickFrequency: 480_000_000\n"
platform += "\naxiSramUpper: Memory.MappedMemory @ sysbus 0x24080000\n    size: 0x80000\n"
buttons = {
    "F1": ("C", 2), "F2": ("C", 3), "F3": ("C", 5), "F4": ("B", 4),
    "Menu": ("B", 7), "Up": ("B", 3), "Down": ("B", 6),
    "Left": ("C", 1), "Right": ("B", 14), "Mode": ("A", 0),
    "HoldSave": ("A", 2), "AutoRange": ("B", 2),
    "Relative": ("C", 10),
}
for name, (port, pin) in buttons.items():
    platform += (f"\nbutton{name}: Miscellaneous.Button @ gpioPort{port} {pin}\n"
                 f"    invert: {'false' if name == 'Relative' else 'true'}\n"
                 f"    -> gpioPort{port}@{pin}\n")
destination = root / "build/emulator/stm32h7b0_probe.repl"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(platform)
print(destination)
