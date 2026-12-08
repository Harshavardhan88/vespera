import Foundation
import CoreBluetooth
import Combine

/// Native iOS CoreBluetooth Low-Latency Client for VesperaPad Windows BLE GATT Server.
/// Sends 16-byte Little-Endian gamepad frames using `.withoutResponse` (zero ACK wait!).
final class BLEGamepadClient: NSObject, ObservableObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    static let serviceUUID = CBUUID(string: "76657370-6572-6170-6164-000000000001")
    static let stateUUID   = CBUUID(string: "76657370-6572-6170-6164-000000000002")
    static let pingUUID    = CBUUID(string: "76657370-6572-6170-6164-000000000003")

    @Published var statusText: String = "Scanning BLE..."
    @Published var isConnected: Bool = false
    @Published var rttMs: Double = 0.0

    private var central: CBCentralManager!
    private var peripheral: CBPeripheral?
    private var stateChar: CBCharacteristic?
    private var pingChar: CBCharacteristic?
    private var seq: UInt16 = 0
    private var lastPingAt: CFAbsoluteTime = 0

    override init() {
        super.init()
        central = CBCentralManager(delegate: self, queue: DispatchQueue(label: "vesperapad.ble", qos: .userInteractive))
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        if central.state == .poweredOn {
            central.scanForPeripherals(withServices: [Self.serviceUUID], options: [CBCentralManagerScanOptionAllowDuplicatesKey: false])
        } else {
            DispatchQueue.main.async { self.statusText = "Bluetooth Off" }
        }
    }

    func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral, advertisementData: [String : Any], rssi RSSI: NSNumber) {
        self.peripheral = peripheral
        self.peripheral?.delegate = self
        central.stopScan()
        central.connect(peripheral, options: nil)
        DispatchQueue.main.async { self.statusText = "Connecting BLE..." }
    }

    func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        peripheral.discoverServices([Self.serviceUUID])
    }

    func centralManager(_ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral, error: Error?) {
        DispatchQueue.main.async {
            self.isConnected = false
            self.statusText = "Reconnecting BLE..."
        }
        central.scanForPeripherals(withServices: [Self.serviceUUID], options: nil)
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: Error?) {
        guard let svc = peripheral.services?.first(where: { $0.uuid == Self.serviceUUID }) else { return }
        peripheral.discoverCharacteristics([Self.stateUUID, Self.pingUUID], for: svc)
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverCharacteristicsFor service: CBService, error: Error?) {
        for ch in service.characteristics ?? [] {
            if ch.uuid == Self.stateUUID { stateChar = ch }
            if ch.uuid == Self.pingUUID {
                pingChar = ch
                peripheral.setNotifyValue(true, for: ch)
            }
        }
        DispatchQueue.main.async {
            self.isConnected = (self.stateChar != nil)
            self.statusText = self.isConnected ? "BLUETOOTH LE" : "Service Missing"
        }
    }

    func peripheral(_ peripheral: CBPeripheral, didUpdateValueFor characteristic: CBCharacteristic, error: Error?) {
        if characteristic.uuid == Self.pingUUID {
            let ms = (CFAbsoluteTimeGetCurrent() - lastPingAt) * 1000.0
            DispatchQueue.main.async { self.rttMs = ms }
        }
    }

    func sendState(buttons: UInt16, steer: Float, brake: Float, throttle: Float) {
        guard let p = peripheral, let ch = stateChar, p.canSendWriteWithoutResponse else { return }
        seq &+= 1
        var pkt = Data(count: 16)
        pkt[0] = 0x56 // 'V'
        pkt[1] = 0x01 // STATE
        pkt[2] = UInt8(seq & 0xFF); pkt[3] = UInt8(seq >> 8)
        pkt[4] = UInt8(buttons & 0xFF); pkt[5] = UInt8(buttons >> 8)
        let lx = Int16(max(-32767, min(32767, Int(steer * 32767))))
        pkt[6] = UInt8(bitPattern: Int8(truncatingIfNeeded: lx))
        pkt[7] = UInt8(bitPattern: Int8(truncatingIfNeeded: lx >> 8))
        pkt[14] = UInt8(max(0, min(255, Int(brake * 255))))
        pkt[15] = UInt8(max(0, min(255, Int(throttle * 255))))
        p.writeValue(pkt, for: ch, type: .withoutResponse)
    }

    func sendPing() {
        guard let p = peripheral, let ch = pingChar else { return }
        lastPingAt = CFAbsoluteTimeGetCurrent()
        let pkt = Data([0x56, 0x02, 0x01, 0x00, 0x00, 0x00])
        p.writeValue(pkt, for: ch, type: .withoutResponse)
    }
}
