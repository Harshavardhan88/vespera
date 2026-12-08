#include <iostream>
#include <cassert>
#include <cmath>
#include "protocol.hpp"

int main() {
    using namespace vesperapad;

    // 1. Exact 16-byte roundtrip
    GamepadState in{};
    in.seq = 4201;
    in.buttons = Btn::RIGHT_SHOULDER | Btn::A | Btn::DPAD_UP;
    in.lx = -24576;
    in.ly = 12345;
    in.rx = -1000;
    in.ry = 32767;
    in.lt = 180;
    in.rt = 255;

    uint8_t wire[PACKET_SIZE]{};
    encode_state_packet(in, wire);
    assert(wire[0] == PACKET_MAGIC);
    assert(wire[1] == PKT_TYPE_STATE);

    GamepadState out{};
    assert(decode_state_packet(wire, PACKET_SIZE, out));
    assert(out.seq == in.seq);
    assert(out.buttons == in.buttons);
    assert(out.lx == in.lx);
    assert(out.ly == in.ly);
    assert(out.rx == in.rx);
    assert(out.ry == in.ry);
    assert(out.lt == in.lt);
    assert(out.rt == in.rt);

    // 2. Reject corrupt magic or truncated packets
    uint8_t badMagic[PACKET_SIZE];
    std::memcpy(badMagic, wire, PACKET_SIZE);
    badMagic[0] = 0x00;
    assert(!decode_state_packet(badMagic, PACKET_SIZE, out));
    assert(!decode_state_packet(wire, PACKET_SIZE - 1, out));

    // 3. Wrap-safe monotonic sequence check (out-of-order rejection)
    assert(is_sequence_newer(10, 0, false));
    assert(is_sequence_newer(11, 10, true));
    assert(!is_sequence_newer(10, 10, true));
    assert(!is_sequence_newer(9, 10, true));
    assert(is_sequence_newer(2, 65534, true));   // wrap-around forward!
    assert(!is_sequence_newer(65534, 2, true));  // stale pre-wrap packet rejected!

    // 4. Symmetric deadzone rescaling
    assert(apply_axis_deadzone(500, 0.03f) == 0);
    assert(apply_axis_deadzone(-500, 0.03f) == 0);
    assert(apply_axis_deadzone(32767, 0.03f) == 32767);
    assert(apply_axis_deadzone(-32767, 0.03f) == -32767);

    std::cout << "VESPERAPAD_PROTOCOL_TESTS: 4/4 PASSED\n";
    return 0;
}
