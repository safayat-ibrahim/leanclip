package io.github.safayatibrahim.leanclip

import android.Manifest
import android.app.Activity
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.view.View
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import android.widget.EditText
import java.io.DataOutputStream
import java.util.UUID
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val sppUuid: UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")
    private val worker = Executors.newSingleThreadExecutor()
    private var adapter: BluetoothAdapter? = null
    private var devices: List<BluetoothDevice> = emptyList()
    private lateinit var devicePicker: Spinner
    private lateinit var message: EditText
    private lateinit var status: TextView
    private lateinit var sendButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        adapter = (getSystemService(BLUETOOTH_SERVICE) as BluetoothManager).adapter
        buildUi()
        consumeSharedText(intent)
        if (hasConnectPermission()) refreshDevices() else requestConnectPermission()
    }

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 24, 24, 24)
        }
        root.addView(TextView(this).apply {
            text = "LeanClip"
            textSize = 26f
        })
        root.addView(TextView(this).apply {
            text = "Send text to a paired PC over Bluetooth. Pair devices in Android settings first."
            textSize = 15f
        })
        devicePicker = Spinner(this)
        root.addView(devicePicker)
        message = EditText(this).apply {
            hint = "Text to send"
            minLines = 5
            gravity = android.view.Gravity.TOP
        }
        root.addView(message, LinearLayout.LayoutParams(-1, 0, 1f))
        sendButton = Button(this).apply {
            text = "Send to PC"
            setOnClickListener { sendMessage() }
        }
        root.addView(sendButton)
        status = TextView(this).apply { text = "Choose a paired PC." }
        root.addView(status)
        setContentView(root)
    }

    private fun hasConnectPermission(): Boolean =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.S ||
            checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED

    private fun requestConnectPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            requestPermissions(arrayOf(Manifest.permission.BLUETOOTH_CONNECT), REQUEST_CONNECT)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_CONNECT && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
            refreshDevices()
        } else if (requestCode == REQUEST_CONNECT) {
            status.text = "Bluetooth permission is needed to list paired devices and connect."
        }
    }

    private fun refreshDevices() {
        if (!hasConnectPermission()) return
        try {
            val bluetooth = adapter
            if (bluetooth == null) {
                status.text = "This device has no Bluetooth adapter."
                return
            }
            if (!bluetooth.isEnabled) {
                status.text = "Turn on Bluetooth and pair your PC in Android settings."
                return
            }
            devices = bluetooth.bondedDevices.sortedBy { it.name ?: it.address }
            val labels = devices.map { "${it.name ?: "Bluetooth device"} — ${it.address}" }
            devicePicker.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, labels)
            status.text = if (devices.isEmpty()) "No paired devices. Pair your PC in Android settings." else "Ready."
        } catch (_: SecurityException) {
            status.text = "Bluetooth permission is needed to list paired devices."
        }
    }

    private fun consumeSharedText(source: Intent?) {
        if (source?.action == Intent.ACTION_SEND && source.type?.startsWith("text/") == true) {
            val shared = source.getCharSequenceExtra(Intent.EXTRA_TEXT)
            if (!shared.isNullOrEmpty()) message.setText(shared)
        }
    }

    private fun sendMessage() {
        val text = message.text.toString()
        if (text.isEmpty()) {
            status.text = "Enter or share some text first."
            return
        }
        if (!hasConnectPermission()) {
            requestConnectPermission()
            return
        }
        val selected = devices.getOrNull(devicePicker.selectedItemPosition)
        if (selected == null) {
            status.text = "Choose a paired PC first."
            return
        }
        sendButton.isEnabled = false
        status.text = "Connecting…"
        worker.execute {
            var socket: BluetoothSocket? = null
            try {
                socket = selected.createRfcommSocketToServiceRecord(sppUuid)
                socket.connect()
                val bytes = text.toByteArray(Charsets.UTF_8)
                if (bytes.isEmpty() || bytes.size > MAX_PAYLOAD_BYTES) {
                    runOnUiThread {
                        status.text = "Text must be between 1 byte and 10 MiB."
                        sendButton.isEnabled = true
                    }
                    return@execute
                }
                DataOutputStream(socket.outputStream).use { output ->
                    output.writeInt(bytes.size)
                    output.write(bytes)
                    output.flush()
                }
                runOnUiThread { status.text = "Sent ${bytes.size} UTF-8 bytes."; sendButton.isEnabled = true }
            } catch (error: Exception) {
                runOnUiThread {
                    status.text = "Send failed: ${error.message ?: error.javaClass.simpleName}"
                    sendButton.isEnabled = true
                }
            } finally {
                try { socket?.close() } catch (_: Exception) {}
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        consumeSharedText(intent)
    }

    override fun onDestroy() {
        worker.shutdownNow()
        super.onDestroy()
    }

    companion object { private const val REQUEST_CONNECT = 41; private const val MAX_PAYLOAD_BYTES = 10 * 1024 * 1024 }
}
