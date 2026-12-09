package org.venicemesh.rp13e

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** USB discovery shell for Seeed XIAO ESP32-S3 + Wio-SX1262. No radio writes. */
class MainActivity : Activity() {
    private lateinit var usb: UsbManager
    private lateinit var output: TextView
    private val permissionAction by lazy { "$packageName.USB_PERMISSION" }

    private val permissionReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action != permissionAction) return
            val device = intent.getParcelableExtra<UsbDevice>(UsbManager.EXTRA_DEVICE)
            val granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)
            append(if (granted && device != null) "USB permission granted for ${describe(device)}.\nSerial/protobuf integration is next." else "USB permission was not granted. No settings changed.")
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        usb = getSystemService(Context.USB_SERVICE) as UsbManager
        val filter = IntentFilter(permissionAction)
        if (android.os.Build.VERSION.SDK_INT >= 33) registerReceiver(permissionReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        else registerReceiver(permissionReceiver, filter)

        val title = TextView(this).apply {
            text = "VENICE MESH\nRP-13E COMPANION"; textSize = 24f
            setTextColor(0xff55d6d2.toInt()); gravity = Gravity.CENTER; setPadding(16, 24, 16, 8)
        }
        output = TextView(this).apply { textSize = 15f; setTextColor(0xffeef5ff.toInt()); setPadding(16, 16, 16, 16) }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(18, 12, 18, 18); setBackgroundColor(0xff0b1220.toInt())
            addView(title, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            addView(Button(this@MainActivity).apply { text = "SCAN USB RADIO"; setOnClickListener { scanDevices() } })
            addView(output, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        }
        setContentView(ScrollView(this).apply { addView(content) })
        scanDevices()
    }

    private fun scanDevices() {
        val devices = usb.deviceList.values.toList()
        val parent = output.parent as? LinearLayout
        while (parent != null && parent.childCount > 3) parent.removeViewAt(3)
        if (devices.isEmpty()) {
            output.text = "No USB device detected. Connect the Seeed kit with USB-C OTG, then tap SCAN USB RADIO.\n\nNo radio configuration or flashing is performed."
            return
        }
        output.text = buildString {
            append("USB devices found: ${devices.size}\n\n")
            devices.forEachIndexed { i, d ->
                append("${i + 1}. ${describe(d)}\nInterfaces: ${d.interfaceCount}\nPermission: ${usb.hasPermission(d)}\n\n")
            }
            append("Tap a device button to grant USB permission. This version does not yet decode Meshtastic packets.")
        }
        devices.forEach { d ->
            parent?.addView(Button(this).apply {
                text = "ALLOW USB: ${d.deviceName}"
                setOnClickListener { requestUsbPermission(d) }
            })
        }
    }

    private fun requestUsbPermission(device: UsbDevice) {
        if (usb.hasPermission(device)) { append("USB permission already granted for ${describe(device)}."); return }
        val intent = PendingIntent.getBroadcast(this, device.deviceId, Intent(permissionAction).setPackage(packageName), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE)
        usb.requestPermission(device, intent)
        append("Android permission prompt requested for ${describe(device)}.")
    }

    private fun describe(d: UsbDevice) = "${d.deviceName} · VID ${d.vendorId.toString(16).padStart(4, '0')} · PID ${d.productId.toString(16).padStart(4, '0')}"
    private fun append(message: String) { output.append("\n$message") }
    override fun onDestroy() {
        try { unregisterReceiver(permissionReceiver) } catch (_: IllegalArgumentException) { }
        super.onDestroy()
    }
}
