package com.vesperapad.android

import android.annotation.SuppressLint
import android.bluetooth.*
import android.content.Context
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID

/**
 * Native Android Low-Latency BLE GATT Client for VesperaPad Windows Host.
 * Requests CONNECTION_PRIORITY_HIGH (7.5ms BLE interval) and writes 16-byte frames
 * with WRITE_TYPE_NO_RESPONSE for minimal gaming latency.
 */
class BleGamepadClient(private val context: Context) {
    companion object {
        val SERVICE_UUID: UUID = UUID.fromString("76657370-6572-6170-6164-000000000001")
        val STATE_UUID: UUID   = UUID.fromString("76657370-6572-6170-6164-000000000002")
        val PING_UUID: UUID    = UUID.fromString("76657370-6572-6170-6164-000000000003")
    }

    private var gatt: BluetoothGatt? = null
    private var stateChar: BluetoothGattCharacteristic? = null
    private var seq: Int = 0
    private val packet = ByteBuffer.allocate(16).order(ByteOrder.LITTLE_ENDIAN)

    @SuppressLint("MissingPermission")
    fun connect(device: BluetoothDevice, onReady: () -> Unit) {
        gatt = device.connectGatt(context, false, object : BluetoothGattCallback() {
            override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
                if (newState == BluetoothProfile.STATE_CONNECTED) {
                    g.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
                    g.discoverServices()
                }
            }
            override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
                stateChar = g.getService(SERVICE_UUID)?.getCharacteristic(STATE_UUID)
                if (stateChar != null) onReady()
            }
        }, BluetoothDevice.TRANSPORT_LE)
    }

    @SuppressLint("MissingPermission")
    fun sendState(buttons: Int, steer: Float, brake: Float, throttle: Float) {
        val g = gatt ?: return
        val ch = stateChar ?: return
        seq = (seq + 1) and 0xFFFF
        packet.clear()
        packet.put(0x56.toByte())
        packet.put(0x01.toByte())
        packet.putShort(seq.toShort())
        packet.putShort(buttons.toShort())
        packet.putShort((steer.coerceIn(-1f, 1f) * 32767f).toInt().toShort())
        packet.putShort(0)
        packet.putShort(0)
        packet.putShort(0)
        packet.put((brake.coerceIn(0f, 1f) * 255f).toInt().toByte())
        packet.put((throttle.coerceIn(0f, 1f) * 255f).toInt().toByte())

        ch.writeType = BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        ch.value = packet.array()
        g.writeCharacteristic(ch)
    }

    @SuppressLint("MissingPermission")
    fun close() {
        gatt?.close()
        gatt = null
        stateChar = null
    }
}
