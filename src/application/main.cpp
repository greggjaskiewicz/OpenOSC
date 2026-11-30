#include "openosc/platform/watchdog.hpp"
#include "openosc/platform/stack_guard.hpp"
#include "openosc/platform/board.hpp"
#include "openosc/platform/usb_trace.hpp"
#include "openosc/platform/clocks.hpp"
#include "openosc/platform/power.hpp"
#include "openosc/display/display.hpp"
#include "openosc/application/controller.hpp"
#include "openosc/application/boot_guard.hpp"
#include "openosc/application/boot_timing.hpp"
#include "openosc/update/crc32.hpp"
#include "openosc/update/layout.hpp"
#include <new>
#ifdef OPENOSC_FREERTOS
#include "FreeRTOS.h"
#include "task.h"
extern "C" volatile uint32_t openosc_rtos_started;
#endif

namespace {
// BootGuard's setting: the run mode written through the normal settings file.
class RunModeSetting final : public openosc::BootGuard::Setting {
public:
    explicit RunModeSetting(openosc::PreferencesFile &file) : file_(file) {}
    bool saveRunMode(uint32_t mode) override {
        auto values = file_.values();
        values.scope.runMode = mode;
        return file_.save(values);
    }
private:
    openosc::PreferencesFile &file_;
};
} // namespace

namespace {
#ifdef OPENOSC_FREERTOS
// DTCM: separate foreground and interrupt stacks. No FreeRTOS heap is linked.
constexpr uint32_t ApplicationStackWords = 9216; // 36 KiB; checked by StackGuard and the RTOS hook.
constexpr uint32_t IdleStackWords = 256;
StaticTask_t applicationTcb, idleTcb;
StackType_t applicationStack[ApplicationStackWords], idleStack[IdleStackWords];
bool bootFrameForTask;
openosc::boot_splash::Style bootStyleForTask;
#endif

void runApplication(bool bootFrame, openosc::boot_splash::Style bootStyle) {
    using namespace openosc;
#ifdef OPENOSC_FREERTOS
    StackGuard::arm(applicationStack);
#endif
    BootTiming::mark(BootTiming::Start);
    BatteryMonitor battery;
    battery.initialize(); // Also configures the shared ADC12 clock.
    McuTemperature mcuTemperature;
    const auto startupTemperature = mcuTemperature.captureStartup();
    LvglDisplay display;
    const bool bootDisplayReady = display.showBootSplash(bootFrame, bootStyle);
    boot_diagnostics.factoryCrc = Crc32::compute(reinterpret_cast<const void*>(layout::FactoryBase), layout::FactoryBytes);
    BootTiming::mark(BootTiming::Crc);
    NorFlash nor;
    BlockDevice disk(nor);
    Filesystem fs(disk);
    const bool norReady = nor.initialize();
    BootTiming::mark(BootTiming::Nor);
    const bool diskReady = norReady && disk.initialize();
    BootTiming::mark(BootTiming::Disk);
    if (diskReady) {
        fs.mountPrepared([] { BootTiming::mark(BootTiming::Fat); });
        boot_diagnostics.flashStatus=fs.result();
    }
    BootTiming::mark(BootTiming::Mounted);
    Watchdog::progress(); // Boot stages are the boot's progress (one pass, WatchdogPolicy::OperationMs).
    PreferencesFile preferences(fs);
    preferences.load();
    Board::configurePe10(preferences.values().mode == unsigned(MeasurementMode::Generator));
    BootTiming::mark(BootTiming::Settings);
    Watchdog::progress();
    // The 360 MHz profile only through its guard (BootGuard), before USB starts (STORE-02).
    BootGuard guard(fs);
    RunModeSetting setting(preferences);
    const auto start = guard.start(preferences.values().scope.runMode, setting);
    BootTiming::mark(BootTiming::Guard);
    Watchdog::progress();
    if (!ClockControl::selectPerformance(start.mode)) {
        boot_diagnostics.error=4;
        // Keep a usable instrument if the profile cannot be locked; no high-rate metadata is fabricated.
        if (!ClockControl::selectPerformance(0)) Watchdog::fatal(4);
    }
    BootTiming::mark(BootTiming::Clocks);
    if (bootDisplayReady) PowerControl::retime();
#ifdef OPENOSC_USB_TRACE
    // Both the DWT timestamp scale and TIM7 divider depend on the selected profile.
    usbtrace::start();
#endif
    ThemeStore themes(fs);
    ScreenshotWriter screenshots(fs);
    // The service lives for the complete firmware lifetime. It holds no DMA memory (the NOR, UART
    // and capture buffers are separate), so it lives in DTCM and AXI keeps room for the arena.
    alignas(DataAccess) static uint8_t dataStorage[sizeof(DataAccess)];
    DataAccess& data = *new (dataStorage) DataAccess(fs);
    data.meter().startupJunction(startupTemperature);
    ApplicationController controller(display, nor, fs, preferences, themes, screenshots, data, battery, mcuTemperature);
    controller.bootGuard(guard, start);
    controller.run();
}

#ifdef OPENOSC_FREERTOS
void applicationTask(void *) {
    openosc_rtos_started = 1;
    runApplication(bootFrameForTask, bootStyleForTask);
}
#endif
} // namespace

#ifdef OPENOSC_FREERTOS
extern "C" volatile uint32_t openosc_rtos_started = 0;
extern "C" void vApplicationGetIdleTaskMemory(StaticTask_t **tcb, StackType_t **stack, uint32_t *words) {
    *tcb = &idleTcb; *stack = idleStack; *words = IdleStackWords;
}
extern "C" void vApplicationStackOverflowHook(TaskHandle_t, char *) {
    openosc::Watchdog::stackOverflow(0);
}
extern "C" void openosc_freertos_assert(void) {
    openosc::Watchdog::fatal(0x52544f53); // RTOS assertion, visible in the reset diagnostics.
}
#endif

int main() {
    using namespace openosc;
#ifndef OPENOSC_FREERTOS
    StackGuard::arm(); // The lowest stack words, checked by the foreground loop.
#endif
    boot_splash::Style bootStyle;
    const bool bootFrame = Display::takeBootFrame(&bootStyle);
    if (!Board::initialize(bootFrame)) Watchdog::fatal(boot_diagnostics.error);
#ifdef OPENOSC_FREERTOS
    bootFrameForTask = bootFrame;
    bootStyleForTask = bootStyle;
    if (!xTaskCreateStatic(applicationTask, "instrument", ApplicationStackWords, nullptr,
                           tskIDLE_PRIORITY + 1, applicationStack, &applicationTcb))
        Watchdog::fatal(0x52544f53);
    vTaskStartScheduler();
    Watchdog::fatal(0x52544f53);
#else
    runApplication(bootFrame, bootStyle);
#endif
}
