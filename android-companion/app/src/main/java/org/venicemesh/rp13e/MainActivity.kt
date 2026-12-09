package org.venicemesh.rp13e

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbDeviceConnection
import android.hardware.usb.UsbManager
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.hoho.android.usbserial.driver.UsbSerialPort
import com.hoho.android.usbserial.driver.UsbSerialProber

/** USB serial receive-only companion for the existing Meshtastic firmware. */
class MainActivity : Activity() {
    private lateinit var usb: UsbManager
    private lateinit var output: TextView
    private lateinit var deviceButtons: LinearLayout
    private var serialPort: UsbSerialPort? = null
    private var serialConnection: UsbDeviceConnection? = null
    @Volatile private var reading = false
    private var serialThread: Thread? = null
    private val framer = MeshtasticSerialFramer()
    private var frameCount = 0
    private val permissionAction by lazy { "$packageName.USB_PERMISSION" }

    private val permissionReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action != permissionAction) return
            @Suppress("DEPRECATION")
            val device = intent.getParcelableExtra<UsbDevice>(UsbManager.EXTRA_DEVICE)
            val granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)
            if (granted && device != null) openSerial(device)
            else append("USB permission denied. No radio settings were changed.")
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
        output = TextView(this).apply {
            textSize = 14f; setTextColor(0xffeef5ff.toInt()); setPadding(16, 16, 16, 16)
            text = "Ready. Scan for the Seeed USB radio."
        }
        deviceButtons = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(18, 12, 18, 18); setBackgroundColor(0xff0b1220.toInt())
            addView(title, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            addView(Button(this@MainActivity).apply { text = "SCAN USB RADIO"; setOnClickListener { scanDevices() } })
            addView(Button(this@MainActivity).apply { text = "DISCONNECT"; setOnClickListener { stopSerial("Disconnected by user.") } })
            addView(deviceButtons, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            addView(output, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        }
        setContentView(ScrollView(this).apply { addView(content) })
        scanDevices()
    }

    private fun scanDevices() {
        val devices = usb.deviceList.values.toList()
        deviceButtons.removeAllViews()
        if (devices.isEmpty()) {
            output.text = "No USB device detected. Connect the Seeed kit with USB-C OTG, then tap SCAN USB RADIO.\n\nNo radio configuration or flashing is performed."
            return
        }
        output.text = buildString {
            append("USB devices found: ${devices.size}\n")
            devices.forEachIndexed { i, d ->
                append("${i + 1}. ${describe(d)}\nInterfaces: ${d.interfaceCount}\nPermission: ${usb.hasPermission(d)}\n")
            }
            append("\nChoose CONNECT to open a receive-only serial session.")
        }
        devices.forEach { device ->
            deviceButtons.addView(Button(this).apply {
                text = "CONNECT: ${device.deviceName}"
                setOnClickListener {
                    if (usb.hasPermission(device)) openSerial(device) else requestUsbPermission(device)
                }
            })
        }
    }

    private fun requestUsbPermission(device: UsbDevice) {
        val intent = PendingIntent.getBroadcast(
            this, device.deviceId, Intent(permissionAction).setPackage(packageName),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE
        )
        usb.requestPermission(device, intent)
        append("Android USB permission prompt requested for ${describe(device)}.")
    }

    private fun openSerial(device: UsbDevice) {
        stopSerial(null)
        try {
            val driver = UsbSerialProber.getDefaultProber().probeDevice(device)
                ?: throw IllegalStateException("No supported USB serial driver found for this device.")
            val port = driver.ports.firstOrNull()
                ?: throw IllegalStateException("USB serial driver exposed no ports.")
            val connection = usb.openDevice(device)
                ?: throw IllegalStateException("Android could not open the USB device.")

            port.open(connection)
            port.setParameters(115200, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE)
            serialPort = port
            serialConnection = connection
            framer.reset()
            frameCount = 0
            reading = true
            append("Serial connected: ${describe(device)}\n115200 baud, 8-N-1. RECEIVE ONLY; no transmit/config commands are sent.")

            serialThread = Thread({
                val buffer = ByteArray(1024)
                try {
                    while (reading && !Thread.currentThread().isInterrupted) {
                        val count = port.read(buffer, 1000)
                        if (count > 0) {
                            val frames = framer.feed(buffer, count)
                            for (payload in frames) {
                                frameCount++
                                val decoded = try { MeshtasticProtoDecoder.decode(payload) } catch (_: Exception) { null }
                                runOnUiThread {
                                    if (decoded != null) {
                                        append("Meshtastic protobuf decoded · FromRadio ID ${decoded.packetId} · ${payload.size} bytes · frame #$frameCount")
                                    } else {
                                        append("Serial frame #$frameCount · ${payload.size} bytes · protobuf decode failed (unsupported or incomplete payload)")
                                    }
                                }
                            }
                        }
                    }
                } catch (e: Exception) {
                    if (reading) runOnUiThread { append("Serial read stopped: ${e.message ?: e.javaClass.simpleName}") }
                }
            }, "venice-usb-serial-reader").also { it.start() }
        } catch (e: Exception) {
            stopSerial(null)
            append("Could not open serial: ${e.message ?: e.javaClass.simpleName}")
        }
    }

    private fun stopSerial(message: String?) {
        reading = false
        serialThread?.interrupt()
        serialThread = null
        try { serialPort?.close() } catch (_: Exception) { }
        try { serialConnection?.close() } catch (_: Exception) { }
        serialPort = null
        serialConnection = null
        framer.reset()
        if (message != null) append(message)
    }

    private fun describe(d: UsbDevice) =
        "${d.deviceName} · VID ${d.vendorId.toString(16).padStart(4, '0')} · PID ${d.productId.toString(16).padStart(4, '0')}"

    private fun append(message: String) {
        output.append("\n$message")
    }

    override fun onDestroy() {
        stopSerial(null)
        try { unregisterReceiver(permissionReceiver) } catch (_: IllegalArgumentException) { }
        super.onDestroy()
    }
}
