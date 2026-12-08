#include <iostream>
#include <iomanip>
#include <atomic>
#include <chrono>
#include <thread>
#include <mutex>
#include <csignal>
#include <string>
#include <vector>

#include "protocol.hpp"
#include "vigem_xbox360.hpp"
#include "ble_gatt_server.hpp"
#include "ws_udp_server.hpp"

#include <iphlpapi.h>
#pragma comment(lib, "iphlpapi.lib")

namespace {

std::atomic<bool> g_running{ true };

BOOL WINAPI console_ctrl_handler(DWORD ctrlType) {
    if (ctrlType == CTRL_C_EVENT || ctrlType == CTRL_CLOSE_EVENT || ctrlType == CTRL_BREAK_EVENT) {
        g_running.store(false);
        return TRUE;
    }
    return FALSE;
}

std::vector<std::string> get_local_ipv4_addresses() {
    std::vector<std::string> ips;
    ULONG sz = 16384;
    std::vector<uint8_t> buf(sz);
    auto* adapters = reinterpret_cast<PIP_ADAPTER_ADDRESSES>(buf.data());
    if (GetAdaptersAddresses(AF_INET, GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER, nullptr, adapters, &sz) == NO_ERROR) {
        for (auto* a = adapters; a != nullptr; a = a->Next) {
            if (a->OperStatus != IfOperStatusUp) continue;
            for (auto* u = a->FirstUnicastAddress; u != nullptr; u = u->Next) {
                auto* sin = reinterpret_cast<sockaddr_in*>(u->Address.lpSockaddr);
                char ipStr[INET_ADDRSTRLEN]{};
                inet_ntop(AF_INET, &sin->sin_addr, ipStr, sizeof(ipStr));
                std::string s(ipStr);
                if (s.rfind("127.", 0) == 0 || s.rfind("169.254.", 0) == 0) continue;
                ips.push_back(s);
            }
        }
    }
    return ips;
}

} // namespace

int main(int argc, char** argv) {
    winrt::init_apartment(winrt::apartment_type::multi_threaded);
    SetConsoleCtrlHandler(console_ctrl_handler, TRUE);

    uint16_t httpPort = 4747;
    uint16_t udpPort = 47470;
    std::string webRoot = "V:\\VesperaPad\\web";
    int smokeSeconds = 0;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--web-root" && i + 1 < argc) webRoot = argv[++i];
        else if (arg == "--port" && i + 1 < argc) httpPort = static_cast<uint16_t>(std::stoi(argv[++i]));
        else if (arg == "--smoke-seconds" && i + 1 < argc) smokeSeconds = std::stoi(argv[++i]);
    }

    WSADATA wsa{};
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        std::cerr << "[ERROR] WSAStartup failed.\n";
        return 1;
    }

    vesperapad::VirtualGamepadOutput gamepad;
    gamepad.init();

    std::mutex stateMtx;
    uint16_t lastSeq = 0;
    bool hasLastSeq = false;
    vesperapad::GamepadState latestState{};
    vesperapad::TransportKind activeTransport = vesperapad::TransportKind::None;
    std::atomic<uint64_t> packetCount{ 0 };
    auto lastPacketTime = std::chrono::steady_clock::now();

    auto handle_incoming = [&](const vesperapad::GamepadState& st, vesperapad::TransportKind transport) {
        std::lock_guard<std::mutex> lock(stateMtx);
        // Reset sequence window if switching transport or after > 500ms idle
        auto now = std::chrono::steady_clock::now();
        const auto idleMs = std::chrono::duration_cast<std::chrono::milliseconds>(now - lastPacketTime).count();
        if (transport != activeTransport || idleMs > 500) {
            hasLastSeq = false;
        }
        if (!vesperapad::is_sequence_newer(st.seq, lastSeq, hasLastSeq)) {
            return;
        }
        lastSeq = st.seq;
        hasLastSeq = true;
        latestState = st;
        activeTransport = transport;
        lastPacketTime = now;
        packetCount.fetch_add(1, std::memory_order_relaxed);
        gamepad.submit(st);
    };

    vesperapad::BleGattGamepadServer bleServer;
    std::string bleStatus;
    bleServer.start(
        [&](const vesperapad::GamepadState& st) { handle_incoming(st, vesperapad::TransportKind::BluetoothLE); },
        bleStatus);

    vesperapad::LowLatencyNetServer netServer;
    if (!netServer.start(httpPort, udpPort, webRoot, handle_incoming)) {
        std::cerr << "[ERROR] Could not bind HTTP/WS port " << httpPort << ".\n";
        bleServer.stop();
        WSACleanup();
        return 1;
    }

    std::cout << "====================================================================\n";
    std::cout << "  VESPERAPAD HOST v1.0  |  LOW-LATENCY BLUETOOTH + WI-FI GAMEPAD\n";
    std::cout << "====================================================================\n";
    std::cout << "  OUTPUT    : " << gamepad.backend_name() << "\n";
    std::cout << "  BLUETOOTH : " << bleStatus << "\n";
    std::cout << "  BLE UUID  : 76657370-6572-6170-6164-000000000001\n";
    std::cout << "  WI-FI UDP : port " << udpPort << " (16-byte raw binary)\n";
    auto ips = get_local_ipv4_addresses();
    for (const auto& ip : ips) {
        std::cout << "  PHONE URL : http://" << ip << ":" << httpPort << "  (iOS Safari / Bluefy / Android Chrome)\n";
    }
    if (ips.empty()) {
        std::cout << "  PHONE URL : http://127.0.0.1:" << httpPort << "\n";
    }
    std::cout << "--------------------------------------------------------------------\n";
    std::cout << "  Press Ctrl+C to stop cleanly.\n" << std::flush;

    const auto startTime = std::chrono::steady_clock::now();
    uint64_t prevPkts = 0;

    while (g_running.load()) {
        std::this_thread::sleep_for(std::chrono::milliseconds(500));

        const uint64_t curPkts = packetCount.load(std::memory_order_relaxed);
        const uint64_t hz = (curPkts - prevPkts) * 2;
        prevPkts = curPkts;

        // Fail-safe neutral if phone disconnects for > 1.2s so car never sticks at full throttle!
        {
            std::lock_guard<std::mutex> lock(stateMtx);
            auto idleMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - lastPacketTime).count();
            if (activeTransport != vesperapad::TransportKind::None && idleMs > 1200) {
                gamepad.reset_neutral();
                activeTransport = vesperapad::TransportKind::None;
                hasLastSeq = false;
            }
            if (smokeSeconds == 0) {
                std::cout << "\r  [" << vesperapad::transport_name(activeTransport)
                          << "] Rate: " << std::setw(3) << hz << " Hz"
                          << " | Steer: " << std::setw(6) << latestState.lx
                          << " | Thr: " << std::setw(3) << static_cast<int>(latestState.rt)
                          << " | Brk: " << std::setw(3) << static_cast<int>(latestState.lt)
                          << " | Btn: 0x" << std::hex << std::setw(4) << std::setfill('0') << latestState.buttons
                          << std::dec << std::setfill(' ') << "   " << std::flush;
            }
        }

        if (smokeSeconds > 0) {
            auto elapsed = std::chrono::duration_cast<std::chrono::seconds>(
                std::chrono::steady_clock::now() - startTime).count();
            if (elapsed >= smokeSeconds) {
                break;
            }
        }
    }

    std::cout << "\n[VesperaPad] Shutting down cleanly...\n";
    netServer.stop();
    bleServer.stop();
    gamepad.shutdown();
    WSACleanup();
    winrt::uninit_apartment();
    return 0;
}
