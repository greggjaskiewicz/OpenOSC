#include "FreeRTOS.h"
#include "task.h"
#include <stdio.h>

enum { Pulses = 8, StackWords = 1024 };
static StaticTask_t idle_tcb, producer_tcb, consumer_tcb;
static StackType_t idle_stack[configMINIMAL_STACK_SIZE], producer_stack[StackWords], consumer_stack[StackWords];
static TaskHandle_t consumer_handle;
static volatile unsigned received;

void vApplicationGetIdleTaskMemory(StaticTask_t **tcb, StackType_t **stack, configSTACK_DEPTH_TYPE *words) {
    *tcb = &idle_tcb; *stack = idle_stack; *words = configMINIMAL_STACK_SIZE;
}
void vApplicationStackOverflowHook(TaskHandle_t task, char *name) {
    (void)task;
    fprintf(stderr, "stack overflow: %s\n", name);
    abort();
}
static void producer(void *unused) {
    (void)unused;
    for (unsigned i = 0; i < Pulses; ++i) {
        xTaskNotifyGive(consumer_handle);
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    for (;;) vTaskDelay(pdMS_TO_TICKS(100));
}
static void consumer(void *unused) {
    (void)unused;
    for (unsigned i = 0; i < Pulses; ++i) {
        if (ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100)) != 1) abort();
        ++received;
    }
    vTaskEndScheduler();
    for (;;) {}
}
int main(void) {
    consumer_handle = xTaskCreateStatic(consumer, "consumer", StackWords, NULL, 2, consumer_stack, &consumer_tcb);
    if (!consumer_handle || !xTaskCreateStatic(producer, "producer", StackWords, NULL, 1,
                                                producer_stack, &producer_tcb)) return 2;
    vTaskStartScheduler();
    if (received != Pulses) return 1;
    puts("FreeRTOS POSIX smoke: 8 task notifications and timed delays passed");
    return 0;
}
