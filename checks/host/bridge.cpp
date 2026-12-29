// Compile the real sketch as C++ against the small host adapter in IRremote.hpp.
#include "ir_bridge.ino"

int main() {
    setup();
    int byte;
    while ((byte = std::getchar()) != EOF) {
        Serial.pending = byte;
        loop();
    }
    return 0;
}
