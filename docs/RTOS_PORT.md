# Experimental STM32 FreeRTOS port

Build the opt-in images with `pio run -e firmware_rtos` (ZT703S) or
`pio run -e zt706s_firmware_rtos` (ZT706S). The normal images and Recovery stay
on the existing bare-metal build. Do not install the RTOS images on an instrument
until their boot, clock changes, acquisition, USB, shutdown and recovery handoff
have been checked on that model.

This first step starts the existing instrument controller in one statically
allocated FreeRTOS task. It changes the execution context and establishes a
working kernel build; it does **not** yet move instrument services into separate
tasks or change when settings are written. The idle task is also statically
allocated. The application task has a 36 KiB DTCM stack, checked by StackGuard,
and the linker reserves at least 8 KiB of MSP space for exceptions. There is no
FreeRTOS heap.

SysTick continues to advance the HAL millisecond clock and sample input. Once
the application task starts, it also calls the FreeRTOS tick handler. The HAL
reprograms SysTick during performance-profile changes; its priority is set to
the kernel's lowest level in RTOS builds so the kernel tick remains safe.
SVC and PendSV point to the FreeRTOS Cortex-M7 port through the runtime vector
table. No device ISR calls a FreeRTOS API yet.
The HAL's `USE_RTOS` macro remains 0: this HAL version rejects 1 at compile
time; it is not a switch that enables the FreeRTOS kernel.

Before splitting services into tasks, establish ownership of LVGL, FatFs and
the NOR/block-device cache, and measure worst-case foreground latency, USB
enumeration, missed captures and task stack high-water marks on hardware. A
task cannot make a synchronous NOR erase fast or make FatFs access concurrent
without an explicit storage owner.

## Laptop tests and a virtual instrument

`pio test -e native` exercises hardware-independent algorithms.
`pio test -e native_ui` exercises LVGL components and settings screens.
`python3 scripts/test_ui_screens.py` renders the main instrument screens with
synthetic scope records, meter readings, generator state, Bode points and
decoder events under address/undefined-behaviour sanitizers. None of these
starts the STM32 FreeRTOS kernel or runs the device's `ApplicationController`.

A useful laptop simulator should reuse the real controller and views while
substituting explicit interfaces for hardware. The first models would supply
ADC records and trigger events, DMM packets, generator acknowledgements, key
events, a 320 x 240 display, a clock and a file-backed NOR volume. A ZT706S
profile would model its external generator module; the ZT703S profile would
model the DAC path. Delays, corrupt packets, full storage and interrupted
writes should be injectable. That simulator can check UI flows, settings,
recording, shutdown and task handoffs. It cannot prove analog accuracy, DMA
bus timing, power-latch behaviour or USB electrical behaviour; those need a
device. A generic Cortex-M emulator alone cannot supply those instrument
peripherals.

The current first slice is an **LVGL view harness**, available with
`python3 scripts/simulate.py` at `http://127.0.0.1:8765/`. It uses the real
LVGL views for both board builds and offers side controls for synthetic scope
frequency, amplitude, offset and CH2, a DMM voltage, and generator frequency.
Its device-key panel replays raw press/release durations through the firmware's
`KeyGestures` engine, including debounce, long presses and arrow repeats. Hold
MENU to open Settings, tap MENU to enter a page or edit a value, use arrows to
navigate, and F4 to go back. MODE cycles instrument screens. Settings pages use
the firmware's `SettingsMenu`, `SettingsProperties` and `PropertyNavigator`,
with choices changed in memory for the current key history. Reset key history
to start again. Hardware actions and instrument-specific key handlers do not
execute in this view simulator. The `ApplicationController`, STM32 drivers, and
RTOS are not yet running in it. In particular, pressing F1–F4 on the instrument
preview does not select their on-screen cards: those behaviors are in
`ApplicationController::scopeKeys`, `meterKeys`, and `generatorKeys`, which are
not linked into the host harness. The key panel must not be used as evidence
that instrument button flows pass.
`python3 scripts/simulate.py --test` runs parameterized render smoke tests.
`python3 scripts/test_rtos_host.py` runs the same FreeRTOS kernel's POSIX port
with two tasks, notifications and timed delays on the laptop; it does not run
the instrument application. `python3 scripts/bvt.py` runs these tests, the
existing host suites, the main screen layout gate, and both RTOS firmware
builds. `--host-only` skips the cross-compiles.
