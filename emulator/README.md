# Experimental ARM firmware emulator

This runs the ZT703S **ARM firmware ELF** in Renode and displays its RGB565 LCD
framebuffer in a native Qt window. The buttons drive Renode GPIO inputs, so
F1–F4, MODE, MENU, arrows, and the other panel keys reach the firmware's own
input handlers. Closing and reopening the Qt window reconnects to the same
Renode process and preserves its RAM and current screen.

The platform model is still incomplete. It starts from Renode's STM32H7 model,
adds the upper AXI SRAM and panel buttons, and omits SPI4 RX DMA because Renode
1.17.1 crashes in that transfer. NOR settings storage and scope acquisition
therefore report errors. A synthetic internal-flash factory record uses the
firmware's nominal offset row, gain, and interleave correction. It is valid
for UI testing, not measured calibration. The current `firmware_rtos` ELF reaches startup but
hard-faults under this model; the working viewer runs the bare-metal
`firmware` ELF. Do not treat this as a fully emulated ZT703S or ZT706S.

## Run on macOS

Install Renode with `brew install renode/tap/renode`, then from the repository
root:

```sh
pio run -e firmware
python3 -m venv build/emulator/venv
build/emulator/venv/bin/pip install PySide6_Essentials
python3 emulator/make_probe_platform.py
python3 emulator/make_factory_calibration.py
renode --disable-gui --plain -P 12345 emulator/live.resc
```

Leave Renode running. In another terminal, from the repository root:

```sh
build/emulator/venv/bin/python emulator/qt_viewer.py
```

The Qt window uses 2× LCD scaling to fit a 14-inch laptop. Mouse buttons map to
the panel; F1–F4, arrow keys, Return, and M are keyboard shortcuts. Closing
the window leaves Renode running. Run the Qt command again to reconnect.
Stopping Renode powers off the virtual device and loses RAM state.

`boot_bare.resc` is a deterministic boot and framebuffer dump probe;
`key_probe.resc` confirms that a GPIO F1 press reaches firmware diagnostics.
`boot_probe.resc` currently captures the FreeRTOS image's hard fault for
debugging. These scripts use current ELF diagnostic addresses and will need
updates if the firmware's data layout changes.
