#pragma once

// STM32H7B0 application only. The factory-facing Recovery image stays bare metal.
#include "stm32h7xx.h"

#define configUSE_PREEMPTION                    1
#define configUSE_TIME_SLICING                  1
#define configCPU_CLOCK_HZ                      SystemCoreClock
#define configTICK_RATE_HZ                      1000
#define configMAX_PRIORITIES                    4
#define configMINIMAL_STACK_SIZE                256
#define configMAX_TASK_NAME_LEN                 12
#define configUSE_16_BIT_TICKS                  0
#define configUSE_TIMERS                        0
#define configUSE_IDLE_HOOK                     0
#define configUSE_TICK_HOOK                     0
#define configSUPPORT_STATIC_ALLOCATION         1
#define configSUPPORT_DYNAMIC_ALLOCATION        0
#define configCHECK_FOR_STACK_OVERFLOW          2
#define configUSE_MALLOC_FAILED_HOOK            0
#define configUSE_MUTEXES                       0
#define configUSE_RECURSIVE_MUTEXES             0
#define configUSE_COUNTING_SEMAPHORES           0
#define configUSE_TASK_NOTIFICATIONS            1
#define configUSE_PORT_OPTIMISED_TASK_SELECTION 1
#define configCHECK_HANDLER_INSTALLATION        1
#define configPRIO_BITS                         __NVIC_PRIO_BITS
#define configKERNEL_INTERRUPT_PRIORITY         (15U << (8U - configPRIO_BITS))
#define configMAX_SYSCALL_INTERRUPT_PRIORITY    (5U << (8U - configPRIO_BITS))
#define INCLUDE_vTaskDelay                      1
#define INCLUDE_xTaskGetSchedulerState          1

#ifdef __cplusplus
extern "C" {
#endif
void openosc_freertos_assert(void);
#ifdef __cplusplus
}
#endif
#define configASSERT(condition) do { if (!(condition)) openosc_freertos_assert(); } while (0)
