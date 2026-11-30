# FreeRTOS kernel subset

This directory contains the files needed for the OpenOSC STM32 Cortex-M7 port,
copied without modification from [FreeRTOS-Kernel V11.3.0](https://github.com/FreeRTOS/FreeRTOS-Kernel/tree/V11.3.0)
at commit `9b777ae5c5b8e9e456065a00294d1e5f5f9facf5`.
The upstream MIT license is in `LICENSE.md`.

Included: `tasks.c`, `list.c`, upstream `include/`, the GCC ARM_CM7/r0p1 port,
and the upstream GCC POSIX port used only by laptop tests. Both builds use
static tasks, so no heap implementation or queue module is linked.
