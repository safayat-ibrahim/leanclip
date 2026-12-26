package io.github.safayatibrahim.leanclip

import android.Manifest
import android.app.Activity
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import android.widget.EditText
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.io.InputStream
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
    private lateinit var pasteButton: Button
    private var sharedFile: Uri? = null
    private var sharedFileName: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        adapter = (getSystemService(BLUETOOTH_SERVICE) as BluetoothManager).adapter
        buildUi()
        if (hasConnectPermission()) refreshDevices() else requestConnectPermission()
        consumeSharedText(intent)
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
            hint = "Paste or type text to send"
            minLines = 5
            gravity = android.view.Gravity.TOP
        }
        root.addView(message, LinearLayout.LayoutParams(-1, 0, 1f))
        pasteButton = Button(this).apply {
            text = "Paste from clipboard"
            setOnClickListener { pasteFromClipboard() }
        }
        root.addView(pasteButton)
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
        if (source?.action == Intent.ACTION_SEND) {
            sharedFile = null
            sharedFileName = null
            @Suppress("DEPRECATION")
            val uri = source.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
            if (uri != null) {
                sharedFile = uri
                sharedFileName = displayName(uri)
                message.isEnabled = false
                status.text = "Ready to send file: ${sharedFileName ?: "shared file"}"
                return
            }
            message.isEnabled = true
            val shared = source.getCharSequenceExtra(Intent.EXTRA_TEXT)
            if (!shared.isNullOrEmpty()) {
                message.setText(shared)
            }
        }
    }

    private fun pasteFromClipboard() {
        val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
        val clip = clipboard.primaryClip
        if (clip == null || clip.itemCount == 0) {
            status.text = "The clipboard is empty."
            return
        }
        val pasted = clip.getItemAt(0).coerceToText(this)
        if (pasted.isNullOrEmpty()) {
            status.text = "The clipboard does not contain pasteable text."
            return
        }
        sharedFile = null
        sharedFileName = null
        message.isEnabled = true
        message.setText(pasted)
        status.text = "Pasted text into LeanClip. Press Send to PC when ready."
    }

    private fun displayName(uri: Uri): String? =
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }

    private fun sendMessage() {
        val text = message.text.toString()
        val fileUri = sharedFile
        if (fileUri == null && text.isEmpty()) {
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
                val payload = if (fileUri != null) encodeFile(fileUri) else encodeText(text)
                if (payload.size > MAX_PAYLOAD_BYTES) throw IllegalArgumentException("The shared item exceeds 10 MiB.")
                DataOutputStream(socket.outputStream).use { output ->
                    output.writeInt(payload.size)
                    output.write(payload)
                    output.flush()
                }
                runOnUiThread {
                    status.text = if (fileUri == null) {
                        "Sent ${text.toByteArray(Charsets.UTF_8).size} UTF-8 bytes."
                    } else {
                        "Sent ${sharedFileName ?: "file"}; the PC saves files in Documents/LeanClip."
                    }
                    sendButton.isEnabled = true
                }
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

    private fun encodeText(text: String): ByteArray =
        MESSAGE_MAGIC + byteArrayOf(MESSAGE_TEXT) + text.toByteArray(Charsets.UTF_8)

    private fun encodeFile(uri: Uri): ByteArray {
        val name = (sharedFileName ?: displayName(uri) ?: "shared-file").toByteArray(Charsets.UTF_8)
        require(name.isNotEmpty() && name.size <= 0xffff) { "The file name is too long." }
        val contents = contentResolver.openInputStream(uri)?.use { readBounded(it) }
            ?: throw IllegalArgumentException("Could not read the shared file.")
        val result = ByteArrayOutputStream(MESSAGE_MAGIC.size + 3 + name.size + contents.size)
        DataOutputStream(result).use { output ->
            output.write(MESSAGE_MAGIC)
            output.writeByte(MESSAGE_FILE)
            output.writeShort(name.size)
            output.write(name)
            output.write(contents)
        }
        return result.toByteArray()
    }

    private fun readBounded(input: InputStream): ByteArray {
        val result = ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (result.size() + count > MAX_PAYLOAD_BYTES - MESSAGE_MAGIC.size - 3) {
                throw IllegalArgumentException("The shared file exceeds 10 MiB.")
            }
            result.write(buffer, 0, count)
        }
        return result.toByteArray()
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

    companion object {
        private const val REQUEST_CONNECT = 41
        private const val MAX_PAYLOAD_BYTES = 10 * 1024 * 1024
        private val MESSAGE_MAGIC = byteArrayOf(76, 67, 80, 49)
        private const val MESSAGE_TEXT = 84
        private const val MESSAGE_FILE = 70
    }
}
