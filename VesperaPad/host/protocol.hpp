#pragma once

#include <cstdint>
#include <cstring>
#include <cmath>
#include <algorithm>

namespace vesperapad {

// Fixed 16-byte zero-allocation binary gamepad frame (Little-Endian)
// Byte 0:     Magic (0x56 = 'V')
// Byte 1:     Version / PacketType (0x01 = Gamepad State, 0x02 = Ping, 0x03 = Pong)
// Bytes 2-3:  uint16_t Sequence (monotonic, wraps cleanly via signed 16-bit delta)
// Bytes 4-5:  uint16_t Buttons (XUSB_GAMEPAD bitmask)
// Bytes 6-7:  int16_t  LeftStickX  (-32768..32767) -> Steering
// Bytes 8-9:  int16_t  LeftStickY  (-32768..32767)
// Bytes 10-11:int16_t  RightStickX (-32768..32767)
// Bytes 12-13:int16_t  RightStickY (-32768..32767)
// Byte 14:    uint8_t  LeftTrigger  (0..255) -> Brake
// Byte 15:    uint8_t  RightTrigger (0..255) -> Throttle
//
// Note: 16 bytes fits inside a single 20-byte default BLE 4.2 ATT_MTU payload with ZERO fragmentation!

constexpr uint8_t PACKET_MAGIC = 0x56; // 'V'
constexpr uint8_t PKT_TYPE_STATE = 0x01;
constexpr uint8_t PKT_TYPE_PING  = 0x02;
constexpr uint8_t PKT_TYPE_PONG  = 0x03;
constexpr size_t  PACKET_SIZE    = 16;

// Standard XUSB_GAMEPAD button bitmask (matches Xbox 360 & ViGEmBus XUSB_REPORT 1:1)
namespace Btn {
    constexpr uint16_t DPAD_UP        = 0x0001;
    constexpr uint16_t DPAD_DOWN      = 0x0002;
    constexpr uint16_t DPAD_LEFT      = 0x0004;
    constexpr uint16_t DPAD_RIGHT     = 0x0008;
    constexpr uint16_t START          = 0x0010;
    constexpr uint16_t BACK           = 0x0020;
    constexpr uint16_t LEFT_THUMB     = 0x0040;
    constexpr uint16_t RIGHT_THUMB    = 0x0080;
    constexpr uint16_t LEFT_SHOULDER  = 0x0100; // LB -> Shift Down (Q)
    constexpr uint16_t RIGHT_SHOULDER = 0x0200; // RB -> Shift Up (E)
    constexpr uint16_t GUIDE          = 0x0400; // OK / Enter (Menu Confirm)
    constexpr uint16_t A              = 0x1000; // Handbrake (Space)
    constexpr uint16_t B              = 0x2000; // ERS (B)
    constexpr uint16_t X              = 0x4000; // DRS (F)
    constexpr uint16_t Y              = 0x8000; // Camera Toggle (C)
}

struct GamepadState {
    uint16_t seq = 0;
    uint16_t buttons = 0;
    int16_t  lx = 0;
    int16_t  ly = 0;
    int16_t  rx = 0;
    int16_t  ry = 0;
    uint8_t  lt = 0;
    uint8_t  rt = 0;
};

enum class TransportKind : uint8_t {
    None = 0,
    BluetoothLE = 1,
    WebSocket = 2,
    Udp = 3
};

inline const char* transport_name(TransportKind k) {
    switch (k) {
        case TransportKind::BluetoothLE: return "BLUETOOTH LE";
        case TransportKind::WebSocket:   return "WI-FI WS";
        case TransportKind::Udp:         return "WI-FI UDP";
        default:                         return "WAITING";
    }
}

inline bool decode_state_packet(const uint8_t* data, size_t len, GamepadState& out) {
    if (!data || len < PACKET_SIZE) return false;
    if (data[0] != PACKET_MAGIC || data[1] != PKT_TYPE_STATE) return false;

    auto rd_u16 = [](const uint8_t* p) -> uint16_t {
        return static_cast<uint16_t>(p[0]) | (static_cast<uint16_t>(p[1]) << 8);
    };
    auto rd_i16 = [&rd_u16](const uint8_t* p) -> int16_t {
        return static_cast<int16_t>(rd_u16(p));
    };

    out.seq     = rd_u16(data + 2);
    out.buttons = rd_u16(data + 4);
    out.lx      = rd_i16(data + 6);
    out.ly      = rd_i16(data + 8);
    out.rx      = rd_i16(data + 10);
    out.ry      = rd_i16(data + 12);
    out.lt      = data[14];
    out.rt      = data[15];
    return true;
}

inline void encode_state_packet(const GamepadState& st, uint8_t out[PACKET_SIZE]) {
    auto wr_u16 = [](uint8_t* p, uint16_t v) {
        p[0] = static_cast<uint8_t>(v & 0xFF);
        p[1] = static_cast<uint8_t>((v >> 8) & 0xFF);
    };
    out[0] = PACKET_MAGIC;
    out[1] = PKT_TYPE_STATE;
    wr_u16(out + 2, st.seq);
    wr_u16(out + 4, st.buttons);
    wr_u16(out + 6, static_cast<uint16_t>(st.lx));
    wr_u16(out + 8, static_cast<uint16_t>(st.ly));
    wr_u16(out + 10, static_cast<uint16_t>(st.rx));
    wr_u16(out + 12, static_cast<uint16_t>(st.ry));
    out[14] = st.lt;
    out[15] = st.rt;
}

// Wrap-safe sequence freshness check: accepts newer packets or resets after large gap
inline bool is_sequence_newer(uint16_t incoming, uint16_t last_seen, bool has_last) {
    if (!has_last) return true;
    if (incoming == last_seen) return false;
    const int16_t delta = static_cast<int16_t>(incoming - last_seen);
    return delta > 0;
}

// Apply subtle symmetric steering deadzone so parked thumbs/gyro never drift
inline int16_t apply_axis_deadzone(int16_t raw, float deadzone_frac = 0.03f) {
    const float norm = static_cast<float>(raw) / 32767.0f;
    const float mag = std::fabs(norm);
    if (mag <= deadzone_frac) return 0;
    const float rescaled = (mag - deadzone_frac) / (1.0f - deadzone_frac);
    const float clamped = std::clamp(rescaled, 0.0f, 1.0f) * (norm < 0.0f ? -1.0f : 1.0f);
    return static_cast<int16_t>(std::lround(clamped * 32767.0f));
}

} // namespace vesperapad
