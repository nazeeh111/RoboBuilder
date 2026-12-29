// Host substitutes for Arduino I/O. No USB, GPIO or actual IR transmitter.
#pragma once
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#define F(x) (x)

struct FakeSerial {
    int pending = -1;
    void begin(long rate) { assert(rate == 115200); }
    int available() const { return pending >= 0; }
    int read() {
        int c = pending;
        pending = -1;
        return c;
    }
    void println(const char *text) {
        std::printf("%s\r\n", text);
        std::fflush(stdout);
    }
} Serial;

struct PulseCollector {
    void begin(int pin) { assert(pin == 3); }
    void sendRaw(const uint16_t *us, int count, int khz) {
        assert(khz == 38 && count == 35);
        assert(us[0] == 158 && us[1] == 1026 && us[34] == 158);
        unsigned message = 0, elapsed = us[0] + us[1] + us[34];
        for (int i = 2; i < 34; i += 2) {
            assert(us[i] == 158 && (us[i + 1] == 263 || us[i + 1] == 553));
            message = (message << 1) | (us[i + 1] == 553);
            elapsed += us[i] + us[i + 1];
        }
        std::fprintf(stderr, "frame %04x %u\n", message, elapsed);
    }
} IrSender;

inline void delay(unsigned ms) {
    std::fprintf(stderr, "gap %u\n", ms);
}
