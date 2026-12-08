#pragma once

#include <functional>
#include <string>
#include <vector>
#include <atomic>
#include <cstdint>
#include "protocol.hpp"

#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Storage.Streams.h>
#include <winrt/Windows.Devices.Bluetooth.h>
#include <winrt/Windows.Devices.Bluetooth.GenericAttributeProfile.h>

#pragma comment(lib, "windowsapp.lib")

namespace vesperapad {

// Custom 128-bit VesperaPad BLE GATT Service & Characteristics
// Service:    76657370-6572-6170-6164-000000000001 ("vesperapad" + 1)
// State RX:   76657370-6572-6170-6164-000000000002 (WriteWithoutResponse — 16-byte binary frames, zero ACK delay!)
// Ping/Pong:  76657370-6572-6170-6164-000000000003 (WriteWithoutResponse + Notify — live BLE RTT ms telemetry!)
inline const winrt::guid VESPERAPAD_BLE_SERVICE_UUID{
    0x76657370, 0x6572, 0x6170, { 0x61, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01 }
};
inline const winrt::guid VESPERAPAD_BLE_STATE_CHAR_UUID{
    0x76657370, 0x6572, 0x6170, { 0x61, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02 }
};
inline const winrt::guid VESPERAPAD_BLE_PING_CHAR_UUID{
    0x76657370, 0x6572, 0x6170, { 0x61, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x03 }
};

class BleGattGamepadServer {
public:
    using StateCallback = std::function<void(const GamepadState&)>;

    bool start(StateCallback on_state, std::string& out_status) {
        using namespace winrt::Windows::Devices::Bluetooth;
        using namespace winrt::Windows::Devices::Bluetooth::GenericAttributeProfile;
        using namespace winrt::Windows::Storage::Streams;

        on_state_ = std::move(on_state);
        try {
            auto adapter = BluetoothAdapter::GetDefaultAsync().get();
            if (!adapter) {
                out_status = "No Bluetooth adapter found";
                return false;
            }
            if (!adapter.IsPeripheralRoleSupported()) {
                out_status = "Bluetooth radio does not support BLE Peripheral Role";
                return false;
            }

            auto providerRes = GattServiceProvider::CreateAsync(VESPERAPAD_BLE_SERVICE_UUID).get();
            if (providerRes.Error() != BluetoothError::Success) {
                out_status = "GattServiceProvider::CreateAsync failed";
                return false;
            }
            provider_ = providerRes.ServiceProvider();

            // 1. State Characteristic: WriteWithoutResponse for minimum-latency 16-byte controller frames
            GattLocalCharacteristicParameters stateParams;
            stateParams.CharacteristicProperties(
                GattCharacteristicProperties::WriteWithoutResponse | GattCharacteristicProperties::Write);
            stateParams.WriteProtectionLevel(GattProtectionLevel::Plain);
            stateParams.UserDescription(L"VesperaPad 16-Byte Gamepad Frame");

            auto stateCharRes = provider_.Service().CreateCharacteristicAsync(VESPERAPAD_BLE_STATE_CHAR_UUID, stateParams).get();
            if (stateCharRes.Error() != BluetoothError::Success) {
                out_status = "Failed to create BLE State characteristic";
                return false;
            }
            state_char_ = stateCharRes.Characteristic();

            state_write_token_ = state_char_.WriteRequested(
                [this](GattLocalCharacteristic const&, GattWriteRequestedEventArgs const& args) {
                    auto deferral = args.GetDeferral();
                    try {
                        auto req = args.GetRequestAsync().get();
                        if (req) {
                            auto reader = DataReader::FromBuffer(req.Value());
                            const uint32_t len = reader.UnconsumedBufferLength();
                            if (len >= PACKET_SIZE) {
                                uint8_t buf[PACKET_SIZE];
                                reader.ReadBytes(winrt::array_view<uint8_t>(buf, buf + PACKET_SIZE));
                                GamepadState st{};
                                if (decode_state_packet(buf, PACKET_SIZE, st) && on_state_) {
                                    on_state_(st);
                                }
                            }
                            if (req.Option() == GattWriteOption::WriteWithResponse) {
                                req.Respond();
                            }
                        }
                    } catch (...) {}
                    deferral.Complete();
                });

            // 2. Ping/Pong Characteristic for live BLE RTT measurement on phone
            GattLocalCharacteristicParameters pingParams;
            pingParams.CharacteristicProperties(
                GattCharacteristicProperties::WriteWithoutResponse | GattCharacteristicProperties::Notify);
            pingParams.WriteProtectionLevel(GattProtectionLevel::Plain);
            pingParams.UserDescription(L"VesperaPad BLE Ping/Pong");

            auto pingCharRes = provider_.Service().CreateCharacteristicAsync(VESPERAPAD_BLE_PING_CHAR_UUID, pingParams).get();
            if (pingCharRes.Error() == BluetoothError::Success) {
                ping_char_ = pingCharRes.Characteristic();
                ping_write_token_ = ping_char_.WriteRequested(
                    [this](GattLocalCharacteristic const&, GattWriteRequestedEventArgs const& args) {
                        auto deferral = args.GetDeferral();
                        try {
                            auto req = args.GetRequestAsync().get();
                            if (req && ping_char_) {
                                auto buf = req.Value();
                                if (buf && buf.Length() >= 4) {
                                    // Echo payload directly back via Notify for instant client RTT calculation
                                    ping_char_.NotifyValueAsync(buf);
                                }
                            }
                        } catch (...) {}
                        deferral.Complete();
                    });
            }

            GattServiceProviderAdvertisingParameters advParams;
            advParams.IsConnectable(true);
            advParams.IsDiscoverable(true);
            provider_.StartAdvertising(advParams);

            running_.store(true);
            out_status = "ACTIVE (BLE GATT Advertising - iOS Bluefy/App & Android Chrome/App)";
            return true;
        } catch (winrt::hresult_error const& ex) {
            out_status = "BLE GATT init error: " + winrt::to_string(ex.message());
            return false;
        } catch (...) {
            out_status = "BLE GATT unexpected init error";
            return false;
        }
    }

    void stop() {
        if (!running_.exchange(false)) return;
        try {
            if (state_char_) state_char_.WriteRequested(state_write_token_);
            if (ping_char_)  ping_char_.WriteRequested(ping_write_token_);
            if (provider_)   provider_.StopAdvertising();
        } catch (...) {}
        state_char_ = nullptr;
        ping_char_ = nullptr;
        provider_ = nullptr;
    }

    bool is_running() const { return running_.load(); }

private:
    StateCallback on_state_;
    winrt::Windows::Devices::Bluetooth::GenericAttributeProfile::GattServiceProvider provider_{ nullptr };
    winrt::Windows::Devices::Bluetooth::GenericAttributeProfile::GattLocalCharacteristic state_char_{ nullptr };
    winrt::Windows::Devices::Bluetooth::GenericAttributeProfile::GattLocalCharacteristic ping_char_{ nullptr };
    winrt::event_token state_write_token_{};
    winrt::event_token ping_write_token_{};
    std::atomic<bool> running_{ false };
};

} // namespace vesperapad
