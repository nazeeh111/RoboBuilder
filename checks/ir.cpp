// Exercise all official bridge combo levels using the actual firmware header.
#include "../real_world/firmware/ir_bridge/ir_protocol.h"
#include <cassert>
#include <iostream>
int main() {
    for(int channel=0; channel<4; ++channel) for(int a=-7; a<=8; ++a) for(int b=-7; b<=8; ++b) {
        uint16_t packet=irp::combo_pwm(channel,a,b), raw[irp::RAW_LEN]{};
        irp::raw_timings(packet,raw);
        assert(irp::RAW_LEN==35 && irp::CARRIER_KHZ==38);
        assert(raw[0]==158 && raw[1]==1026 && raw[34]==158);
        unsigned unpacked=0;
        for(int i=0;i<16;++i) {
            assert(raw[2+2*i]==158);
            auto space=raw[3+2*i];
            assert(space==553 || space==263);
            unpacked=(unpacked<<1)|(space==553);
        }
        assert(unpacked==packet);
        assert((packet>>12)==4+channel);
        assert(((packet>>8)&15)==(b&15));
        assert(((packet>>4)&15)==(a&15));
        assert(((packet>>12)^((packet>>8)&15)^((packet>>4)&15)^(packet&15))==15);
    }
    std::cout<<"1024 combo frames passed\n";
}
