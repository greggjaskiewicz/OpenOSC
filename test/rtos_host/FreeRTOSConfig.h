#pragma once

// Host-only FreeRTOS scheduling smoke test; the STM32 uses include/FreeRTOSConfig.h.
#include <stdlib.h>
#define configUSE_PREEMPTION                    1
#define configCPU_CLOCK_HZ                      1000000UL
#define configTICK_RATE_HZ                      1000
#define configMAX_PRIORITIES                    4
#define configMINIMAL_STACK_SIZE                512
#define configMAX_TASK_NAME_LEN                 12
#define configUSE_16_BIT_TICKS                  0
#define configUSE_TIMERS                        0
#define configUSE_IDLE_HOOK                     0
#define configUSE_TICK_HOOK                     0
#define configSUPPORT_STATIC_ALLOCATION         1
#define configSUPPORT_DYNAMIC_ALLOCATION        0
#define configUSE_TASK_NOTIFICATIONS            1
#define configCHECK_FOR_STACK_OVERFLOW          2
#define INCLUDE_vTaskDelay                      1
#define INCLUDE_vTaskEndScheduler               1
#define configASSERT(x) do { if (!(x)) abort(); } while (0)
