// Host virtual instrument: render the real LVGL views from controlled synthetic inputs.
// The controller and STM32 hardware drivers are intentionally outside this first slice.
#include "openosc/ui/application_view.hpp"
#include "openosc/i18n/text.hpp"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

using namespace openosc;

namespace {
constexpr unsigned Width = 320, Height = 240, Samples = 4096;
uint16_t buffers[2][Width * Height];
const uint16_t *front = buffers[0];
uint16_t samples[Samples];

void flush(lv_display_t *display, const lv_area_t *, uint8_t *data) {
    front = reinterpret_cast<const uint16_t *>(data);
    lv_display_flush_ready(display);
}
bool bmp() {
    constexpr uint32_t bytes = 54 + Width * Height * 3;
    const uint8_t header[54] = {'B','M', uint8_t(bytes), uint8_t(bytes >> 8), uint8_t(bytes >> 16), 0, 0, 0, 0, 0,
        54, 0, 0, 0, 40, 0, 0, 0, uint8_t(Width), uint8_t(Width >> 8), 0, 0,
        uint8_t(Height), uint8_t(Height >> 8), 0, 0, 1, 0, 24, 0};
    if (std::fwrite(header, 1, sizeof header, stdout) != sizeof header) return false;
    for (int y = int(Height) - 1; y >= 0; --y)
        for (unsigned x = 0; x < Width; ++x) {
            const uint16_t pixel = front[y * Width + x];
            const uint8_t bgr[3] = {uint8_t((pixel & 31) << 3), uint8_t(((pixel >> 5) & 63) << 2), uint8_t((pixel >> 11) << 3)};
            if (std::fwrite(bgr, 1, sizeof bgr, stdout) != sizeof bgr) return false;
        }
    return true;
}
double number(const char *text, double fallback, double low, double high) {
    if (!text) return fallback;
    char *end = nullptr;
    const double value = std::strtod(text, &end);
    return end != text && !*end && std::isfinite(value) && value >= low && value <= high ? value : fallback;
}
} // namespace

int main(int argc, char **argv) {
    // mode, scope Hz, CH1 amplitude in codes, CH1 offset in codes, DMM volts, generator Hz, CH2 enabled.
    if (argc != 8) return 2;
    const unsigned mode = unsigned(number(argv[1], 0, 0, 2));
    const double hz = number(argv[2], 16000, 100, 200000);
    const double amplitude = number(argv[3], 40, 1, 90);
    const double offset = number(argv[4], 0, -60, 60);
    const double volts = number(argv[5], -12.345, -999, 999);
    const double generatorHz = number(argv[6], 1000, 1, 10000000);
    const bool ch2 = number(argv[7], 1, 0, 1) != 0;

    lv_init();
    auto *display = lv_display_create(Width, Height);
    lv_display_set_color_format(display, LV_COLOR_FORMAT_RGB565);
    lv_display_set_buffers(display, buffers[0], buffers[1], sizeof buffers[0], LV_DISPLAY_RENDER_MODE_DIRECT);
    lv_display_set_flush_cb(display, flush);
    ApplicationView view;
    const Theme theme = Theme::defaults(); // ApplicationView retains references to the theme.
    view.build(theme);
    ApplicationState state;
    state.mode = MeasurementMode(mode);
    view.measurement(state);
    view.battery({4, true, false, false, false});

    if (mode == 0) {
        constexpr double SampleRate = 2048000;
        constexpr double Pi = 3.14159265358979323846;
        for (unsigned i = 0; i < Samples; ++i) {
            const int a = int(std::lround(35 + offset + amplitude * std::sin(2 * Pi * hz * i / SampleRate)));
            const int b = ch2 ? (i % 256 < 128 ? -35 : -75) : 0;
            samples[i] = uint16_t(uint8_t(a)) | uint16_t(uint8_t(b)) << 8;
        }
        scope::FrameMetadata metadata;
        metadata.samples = metadata.ring = Samples;
        metadata.samplesPerSecond = {2048000, 1};
        metadata.timebaseNs = 200000;
        metadata.sequence = 1;
        metadata.triggered = true;
        metadata.layout = scope::Layout::Linear;
        for (auto &channel : metadata.channels) {
            channel.enabled = channel.calibrated = true;
            channel.voltsPerCode = .01;
            channel.millivoltsPerDivision = 500;
        }
        metadata.channels[1].enabled = ch2;
        const uint16_t *banks[] = {samples, nullptr, nullptr, nullptr};
        view.capture(scope::FrameView(metadata, banks, Samples), false, 0, DataStatus::Ok);
    } else if (mode == 1) {
        dmm::Result result;
        result.kind = dmm::Kind::Dc;
        result.range = dmm::RangeMode::Auto;
        result.primary = {volts, Quantity::Voltage, DataStatus::Ok};
        std::snprintf(result.mainText, sizeof result.mainText, "%.3f", volts);
        result.rawMagnitude = uint32_t(std::lround(std::abs(volts) * 1000));
        result.decimals = 3;
        std::strcpy(result.unit, "V");
        view.multimeter(result, false, DataStatus::Ok);
        view.multimeterStatus(result, false, DataStatus::Ok);
    } else {
        generator::Snapshot output;
        output.status = DataStatus::Ok;
        output.requested.frequencyHz = {uint32_t(generatorHz), 1};
        output.applied.actualHz = {uint64_t(generatorHz), 1};
        view.generator(output);
    }
    lv_obj_invalidate(lv_screen_active());
    lv_refr_now(display);
    return bmp() ? 0 : 1;
}
