# VesperaPad — Low-Latency Bluetooth LE + Wi-Fi Motorsport Controller

Separate standalone workspace (`V:\VesperaPad`) for turning your **iPhone (iOS)** or **Android** phone into a zero-slop, gaming-grade Racing-First Xbox 360 / XInput controller.

## Quick Start (Under 2 Minutes)
1. **Start the Windows Host:**
   ```powershell
   & "V:\VesperaPad\start_vespera_pad.ps1"
   ```
2. **Connect Your Phone:**
   - **iPhone (Lowest 1–3 ms Ping — Wi-Fi or iPhone USB Hotspot):** Open the `PHONE URL` printed by the host (e.g., `http://192.168.1.7:4747`) in **Safari** → Share → **Add to Home Screen** for fullscreen landscape mode.
   - **iPhone (Bluetooth-Only, Zero Wi-Fi):** Open the controller in **Bluefy** (free iOS WebBLE browser) and tap **BLUETOOTH**, OR build the included native SwiftUI CoreBluetooth client in `mobile-ios/VesperaPadIOS/BLEGamepadClient.swift`. *(iOS Safari blocks WebBluetooth at the OS level.)*
   - **Android (Bluetooth-Only OR 1–3 ms Wi-Fi):** Open the URL in **Chrome** → tap **BLUETOOTH** for direct Windows BLE GATT (`WriteWithoutResponse`), or stay on Wi-Fi for 1–3 ms 120 Hz binary WebSocket.
3. **Optional 1-Click True Analog Xbox 360 Driver (`ViGEmBus`):**
   - Out of the box, `vespera-pad.exe` works immediately via Direct Keyboard Fallback.
   - For **true 16-bit analog steering + 8-bit analog throttle/brake pedals** in Project Vespera & every Windows/Steam game, run once:
     ```powershell
     & "V:\VesperaPad\install_vigembus.ps1"
     ```

## Engineering Architecture (Zero AI Slop)
- **Wire Protocol (`host/protocol.hpp`):** Fixed **16-byte Little-Endian binary frames** (fits inside a single 20-byte BLE ATT_MTU packet with zero fragmentation), wrap-safe monotonic sequence numbers (drops stale/out-of-order packets), symmetric deadzone rescaling, and `1.2 s` disconnect fail-safe neutral reset.
- **Native Windows Host (`bin/vespera-pad.exe`):** Pure C++20 + Win32 + C++/WinRT (zero external dependencies):
  - Native Windows **BLE GATT Server** (`76657370-6572-6170-6164-000000000001`, `WriteWithoutResponse` + Ping/Pong Notify).
  - `TCP_NODELAY` **120 Hz Binary WebSocket** + **Raw UDP (`47470`)** + built-in static PWA server (`4747`).
  - Direct Win32 `SetupAPI` + `DeviceIoControl` **ViGEmBus Xbox 360** kernel driver integration.
