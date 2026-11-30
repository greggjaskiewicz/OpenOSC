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
