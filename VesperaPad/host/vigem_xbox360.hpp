#pragma once

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <setupapi.h>
#include <winioctl.h>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include <mutex>
#include "protocol.hpp"

#pragma comment(lib, "setupapi.lib")
#pragma comment(lib, "user32.lib")

namespace vesperapad {

// Official Nefarius ViGEmBus kernel interface GUID & IOCTL definitions (zero external DLL required!)
// Reference: https://github.com/nefarius/ViGEmBus (MIT / BSD-3-Clause)
static const GUID GUID_DEVINTERFACE_VIGEMBUS =
    { 0x96E42B22, 0xF5E9, 0x42F8, { 0xB0, 0x43, 0xED, 0x0F, 0x93, 0x2F, 0x01, 0x4F } };

constexpr ULONG FILE_DEVICE_BUSENUM_VIGEM = 0x0000002A;
constexpr ULONG IOCTL_VIGEM_BASE = 0x00000801;

constexpr ULONG IOCTL_VIGEM_PLUGIN_TARGET  = CTL_CODE(FILE_DEVICE_BUSENUM_VIGEM, IOCTL_VIGEM_BASE + 0x000, METHOD_BUFFERED, FILE_WRITE_DATA);
constexpr ULONG IOCTL_VIGEM_UNPLUG_TARGET  = CTL_CODE(FILE_DEVICE_BUSENUM_VIGEM, IOCTL_VIGEM_BASE + 0x001, METHOD_BUFFERED, FILE_WRITE_DATA);
constexpr ULONG IOCTL_VIGEM_CHECK_VERSION  = CTL_CODE(FILE_DEVICE_BUSENUM_VIGEM, IOCTL_VIGEM_BASE + 0x002, METHOD_BUFFERED, FILE_WRITE_DATA);
constexpr ULONG IOCTL_XUSB_SUBMIT_REPORT   = CTL_CODE(FILE_DEVICE_BUSENUM_VIGEM, IOCTL_VIGEM_BASE + 0x004, METHOD_BUFFERED, FILE_WRITE_DATA);

constexpr ULONG VIGEM_COMMON_VERSION = 0x0001;
constexpr ULONG VIGEM_TARGET_XBOX360_WIRED = 0;

#pragma pack(push, 1)
struct VIGEM_CHECK_VERSION_REQ {
    ULONG Size;
    ULONG Version;
};

struct VIGEM_PLUGIN_TARGET_REQ {
    ULONG Size;
    ULONG SerialNo;
    ULONG TargetType;
    USHORT VendorId;
    USHORT ProductId;
};

struct VIGEM_UNPLUG_TARGET_REQ {
    ULONG Size;
    ULONG SerialNo;
};

struct XUSB_REPORT_DATA {
    USHORT wButtons;
    BYTE   bLeftTrigger;
    BYTE   bRightTrigger;
    SHORT  sThumbLX;
    SHORT  sThumbLY;
    SHORT  sThumbRX;
    SHORT  sThumbRY;
};

struct XUSB_SUBMIT_REPORT_REQ {
    ULONG Size;
    ULONG SerialNo;
    XUSB_REPORT_DATA Report;
};
#pragma pack(pop)

enum class OutputBackend : uint8_t {
    ViGEmXbox360,
    DirectKeyboardFallback
};

class VirtualGamepadOutput {
public:
    VirtualGamepadOutput() = default;
    ~VirtualGamepadOutput() { shutdown(); }

    bool init() {
        if (try_open_vigem_xbox360()) {
            backend_ = OutputBackend::ViGEmXbox360;
            return true;
        }
        backend_ = OutputBackend::DirectKeyboardFallback;
        return true;
    }

    void shutdown() {
        std::lock_guard<std::mutex> lock(mtx_);
        if (vigem_handle_ != INVALID_HANDLE_VALUE) {
            if (plugged_in_) {
                VIGEM_UNPLUG_TARGET_REQ unplug{};
                unplug.Size = sizeof(unplug);
                unplug.SerialNo = serial_no_;
                DWORD returned = 0;
                DeviceIoControl(vigem_handle_, IOCTL_VIGEM_UNPLUG_TARGET, &unplug, sizeof(unplug), nullptr, 0, &returned, nullptr);
                plugged_in_ = false;
            }
            CloseHandle(vigem_handle_);
            vigem_handle_ = INVALID_HANDLE_VALUE;
        }
        release_all_fallback_keys();
    }

    OutputBackend backend() const { return backend_; }
    const char* backend_name() const {
        return backend_ == OutputBackend::ViGEmXbox360
            ? "ViGEmBus Kernel Xbox 360 (True Analog XInput)"
            : "Direct Keyboard Fallback (Run install_vigembus.ps1 for Analog XInput)";
    }

    bool submit(const GamepadState& st) {
        std::lock_guard<std::mutex> lock(mtx_);
        if (backend_ == OutputBackend::ViGEmXbox360 && vigem_handle_ != INVALID_HANDLE_VALUE && plugged_in_) {
            XUSB_SUBMIT_REPORT_REQ req{};
            req.Size = sizeof(req);
            req.SerialNo = serial_no_;
            req.Report.wButtons      = st.buttons;
            req.Report.bLeftTrigger  = st.lt;
            req.Report.bRightTrigger = st.rt;
            req.Report.sThumbLX      = apply_axis_deadzone(st.lx, 0.03f);
            req.Report.sThumbLY      = apply_axis_deadzone(st.ly, 0.03f);
            req.Report.sThumbRX      = apply_axis_deadzone(st.rx, 0.04f);
            req.Report.sThumbRY      = apply_axis_deadzone(st.ry, 0.04f);

            DWORD returned = 0;
            return DeviceIoControl(vigem_handle_, IOCTL_XUSB_SUBMIT_REPORT, &req, sizeof(req), nullptr, 0, &returned, nullptr) != 0;
        }

        submit_keyboard_fallback(st);
        return true;
    }

    void reset_neutral() {
        GamepadState neutral{};
        submit(neutral);
    }

private:
    bool try_open_vigem_xbox360() {
        HDEVINFO devInfo = SetupDiGetClassDevsW(
            &GUID_DEVINTERFACE_VIGEMBUS,
            nullptr,
            nullptr,
            DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
        if (devInfo == INVALID_HANDLE_VALUE) {
            return false;
        }

        SP_DEVICE_INTERFACE_DATA ifaceData{};
        ifaceData.cbSize = sizeof(ifaceData);
        if (!SetupDiEnumDeviceInterfaces(devInfo, nullptr, &GUID_DEVINTERFACE_VIGEMBUS, 0, &ifaceData)) {
            SetupDiDestroyDeviceInfoList(devInfo);
            return false;
        }

        DWORD requiredSize = 0;
        SetupDiGetDeviceInterfaceDetailW(devInfo, &ifaceData, nullptr, 0, &requiredSize, nullptr);
        if (requiredSize == 0) {
            SetupDiDestroyDeviceInfoList(devInfo);
            return false;
        }

        std::vector<uint8_t> detailBuf(requiredSize);
        auto* detail = reinterpret_cast<SP_DEVICE_INTERFACE_DETAIL_DATA_W*>(detailBuf.data());
        detail->cbSize = sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W);

        if (!SetupDiGetDeviceInterfaceDetailW(devInfo, &ifaceData, detail, requiredSize, nullptr, nullptr)) {
            SetupDiDestroyDeviceInfoList(devInfo);
            return false;
        }

        HANDLE h = CreateFileW(
            detail->DevicePath,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            nullptr,
            OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL | FILE_FLAG_NO_BUFFERING,
            nullptr);
        SetupDiDestroyDeviceInfoList(devInfo);

        if (h == INVALID_HANDLE_VALUE) {
            return false;
        }

        VIGEM_CHECK_VERSION_REQ ver{};
        ver.Size = sizeof(ver);
        ver.Version = VIGEM_COMMON_VERSION;
        DWORD returned = 0;
        if (!DeviceIoControl(h, IOCTL_VIGEM_CHECK_VERSION, &ver, sizeof(ver), nullptr, 0, &returned, nullptr)) {
            CloseHandle(h);
            return false;
        }

        VIGEM_PLUGIN_TARGET_REQ plug{};
        plug.Size = sizeof(plug);
        plug.SerialNo = serial_no_;
        plug.TargetType = VIGEM_TARGET_XBOX360_WIRED;
        plug.VendorId = 0x045E;  // Microsoft
        plug.ProductId = 0x028E; // Xbox 360 Wired Controller
        if (!DeviceIoControl(h, IOCTL_VIGEM_PLUGIN_TARGET, &plug, sizeof(plug), nullptr, 0, &returned, nullptr)) {
            CloseHandle(h);
            return false;
        }

        vigem_handle_ = h;
        plugged_in_ = true;
        return true;
    }

    static bool is_extended_vkey(WORD vk) {
        return vk == VK_UP || vk == VK_DOWN || vk == VK_LEFT || vk == VK_RIGHT ||
               vk == VK_HOME || vk == VK_END || vk == VK_PRIOR || vk == VK_NEXT ||
               vk == VK_INSERT || vk == VK_DELETE;
    }

    void set_vkey(WORD vk, bool down) {
        if (vk >= 256) return;
        if (key_state_[vk] == down) return;
        key_state_[vk] = down;

        // Populate BOTH wVk and hardware wScan WITHOUT KEYEVENTF_SCANCODE so UE5 Slate (WM_KEYDOWN: ESC, Enter, Arrows)
        // AND UE5 Gameplay RawInput (W/A/S/D/Q/E/Space/C/F/B/R) both receive every press & release reliably!
        INPUT inp{};
        inp.type = INPUT_KEYBOARD;
        inp.ki.wVk = vk;
        inp.ki.wScan = static_cast<WORD>(MapVirtualKeyW(vk, MAPVK_VK_TO_VSC));
        DWORD flags = down ? 0 : KEYEVENTF_KEYUP;
        if (is_extended_vkey(vk)) {
            flags |= KEYEVENTF_EXTENDEDKEY;
        }
        inp.ki.dwFlags = flags;
        SendInput(1, &inp, sizeof(INPUT));
    }

    void submit_keyboard_fallback(const GamepadState& st) {
        // Direct racing & menu mapping verified 1:1 against Project Vespera DefaultInput.ini + VesperaSlateMenu.cpp
        set_vkey('W', st.rt > 18);
        set_vkey('S', st.lt > 18);
        set_vkey('A', st.lx < -1600);
        set_vkey('D', st.lx >  1600);
        set_vkey('E', (st.buttons & Btn::RIGHT_SHOULDER) != 0);
        set_vkey('Q', (st.buttons & Btn::LEFT_SHOULDER) != 0);
        set_vkey(VK_SPACE,  (st.buttons & Btn::A) != 0);
        set_vkey('B',       (st.buttons & Btn::B) != 0);
        set_vkey('F',       (st.buttons & Btn::X) != 0);
        set_vkey('C',       (st.buttons & Btn::Y) != 0);
        set_vkey(VK_ESCAPE, (st.buttons & Btn::START) != 0);
        set_vkey('R',       (st.buttons & Btn::BACK) != 0);
        set_vkey(VK_RETURN, (st.buttons & Btn::GUIDE) != 0);
        set_vkey(VK_UP,     (st.buttons & Btn::DPAD_UP) != 0);
        set_vkey(VK_DOWN,   (st.buttons & Btn::DPAD_DOWN) != 0);
        set_vkey(VK_LEFT,   (st.buttons & Btn::DPAD_LEFT) != 0);
        set_vkey(VK_RIGHT,  (st.buttons & Btn::DPAD_RIGHT) != 0);
    }

    void release_all_fallback_keys() {
        for (WORD vk = 0; vk < 256; ++vk) {
            if (key_state_[vk]) {
                set_vkey(vk, false);
            }
        }
    }

    std::mutex mtx_;
    HANDLE vigem_handle_ = INVALID_HANDLE_VALUE;
    ULONG serial_no_ = 1;
    bool plugged_in_ = false;
    OutputBackend backend_ = OutputBackend::DirectKeyboardFallback;
    bool key_state_[256] = {};
};

} // namespace vesperapad
