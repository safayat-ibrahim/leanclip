# LeanClip implementation study guide

This guide explains the first end-to-end implementation added in [PR #1](https://github.com/safayat-ibrahim/leanclip/pull/1). It follows the work from the original design-only repository to the Android-to-PC Bluetooth text sender.

> The PR is open and is not merged into `main`. The source links below point at its branch, `codex/implement-leanclip-mvp`.

## 1. Start by identifying what existed

The original repository had a README and a `.gitignore`, but no Android or desktop code. The README described two ideas:

- An Android Bluetooth HID keyboard that types into the PC.
- An RFCOMM/SPP link with a PC-side receiver.

I implemented the simpler end-to-end route first: **Android sends a user-selected text message to a running PC receiver, which copies it to the PC clipboard.** This is a useful vertical slice because it crosses the whole system boundary without requiring background clipboard access.

The implementation branch is `codex/implement-leanclip-mvp`. The docs-only follow-up PR adds this guide separately.

## 2. See the system as a pipeline

```text
Android share target or text box
              |
              v
       MainActivity.kt
   permission + paired-device picker
              |
              v
   secure RFCOMM/SPP Bluetooth socket
   [4-byte length][UTF-8 text]
              |
              v
  Python receiver on the PC serial port
     validate -> decode -> clipboard
```

Bluetooth pairing is the identity/trust step. The app does not have an account, server, password, API key, or bearer token.

## 3. Add the Android project shell

The Android project is under [android/](https://github.com/safayat-ibrahim/leanclip/tree/codex/implement-leanclip-mvp/android):

- [settings.gradle.kts](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/android/settings.gradle.kts) names the project and includes the `:app` module.
- [build.gradle.kts](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/android/build.gradle.kts) selects the Android Gradle and Kotlin plugins.
- [app/build.gradle.kts](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/android/app/build.gradle.kts) sets the application ID, SDK levels, and app version.
- [AndroidManifest.xml](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/android/app/src/main/AndroidManifest.xml) declares Bluetooth permissions and the app entry point.

The app targets Android 8/API 26 and later. Android 12/API 31 introduced runtime Bluetooth connection permission. The manifest keeps the old Bluetooth permissions for older Android versions and declares `BLUETOOTH_CONNECT` for newer ones. It does not request Bluetooth scanning because it only lists devices already paired in Android settings.

## 4. Build a small user-driven Android screen

The app logic is in [MainActivity.kt](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/android/app/src/main/java/io/github/safayatibrahim/leanclip/MainActivity.kt).

1. **Create the UI.** It has a paired-device picker, a text box, a send button, and a status line. The UI is built with basic Android views to avoid extra UI libraries.
2. **Ask for permission when needed.** On Android 12+, the app requests `BLUETOOTH_CONNECT`. If permission is denied, it explains why the paired-device list is unavailable.
3. **Read paired devices.** It uses `BluetoothAdapter.bondedDevices`; it does not scan the air for unknown devices. Pair the phone and PC in Android settings first.
4. **Accept shared text.** The manifest registers an Android `ACTION_SEND` target for text. `consumeSharedText()` takes `Intent.EXTRA_TEXT` and places it into the text box. The user still chooses when to send it.
5. **Connect and send off the UI thread.** A single-thread executor opens an RFCOMM socket to the chosen paired device, writes one framed message, then closes the socket. The UI gets a success or failure status.

This explicit action avoids silent background clipboard reads, which Android restricts. The app does not run a clipboard watcher.

## 5. Frame the message so Bluetooth reads are unambiguous

A stream socket does not preserve message boundaries. One `read()` call can return part of a message or multiple pieces, so the sender prefixes each message with its byte length:

```text
4-byte unsigned big-endian length | exactly that many UTF-8 bytes
```

In Kotlin, `DataOutputStream.writeInt(bytes.size)` writes the four-byte length, then `write(bytes)` sends the content. The length is the UTF-8 byte count, not the number of visible characters. For example, a non-ASCII character can take multiple UTF-8 bytes.

Both sides cap a message at 10 MiB. The receiver rejects zero and oversized lengths before reading or allocating a payload buffer.

The matching specification is [docs/protocol.md](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/docs/protocol.md).

## 6. Receive text on the desktop

The desktop code is [leanclip_receiver.py](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/desktop/python/leanclip_receiver.py).

1. It reads a local JSON setting to find the Bluetooth serial port.
2. PySerial opens that port. On Windows this is usually an incoming COM port. On Linux it is commonly a BlueZ-managed RFCOMM device.
3. `read_exact()` accumulates bytes until it has the requested count or reaches a timeout. This handles stream fragmentation.
4. The receiver reads the 4-byte header, checks the declared size, then reads exactly that many payload bytes.
5. It decodes strict UTF-8 and uses Pyperclip to replace the desktop clipboard contents.

The receiver logs connection/status information and character counts, not the actual message text. It does not save message history.

Dependencies are listed in [requirements.txt](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/desktop/python/requirements.txt). The example port setting is [config.example.json](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/desktop/python/config.example.json). Copy that file to a local `config.local.json` and change the port. The repository's `.gitignore` excludes local config and device details so real MAC addresses and machine-specific ports are not committed.

## 7. Understand authentication and data handling

There is no app-level credential exchange:

- **Authentication:** Pair the phone and PC through the operating systems. The Android app uses a secure RFCOMM socket to a bonded device, and Bluetooth link security protects the connection.
- **Authorization:** A paired device with access to the receiver's serial endpoint can send text. Unpair devices that should no longer be trusted.
- **Tokens/secrets:** LeanClip creates and stores no OAuth token, API key, password, or session token.
- **Message data:** Text is transient in the Android process and receiver, then is placed into the PC clipboard. Clipboard contents remain subject to the operating system's normal clipboard behavior.
- **Configuration:** The desktop serial port is local machine setup, not an authentication secret. Keep it in ignored local config.

This design relies on OS-level Bluetooth pairing. It does not add an independent application identity check or message signature.

## 8. Follow the setup path

The full instructions are in [docs/setup.md](https://github.com/safayat-ibrahim/leanclip/blob/codex/implement-leanclip-mvp/docs/setup.md). In short:

1. Pair the phone and PC in their Bluetooth settings.
2. Configure an incoming Bluetooth serial port on the PC.
3. Install Python 3 and the packages in `desktop/python/requirements.txt`.
4. Set the local serial port in `config.local.json`.
5. Run `python desktop/python/leanclip_receiver.py --config config.local.json`.
6. Open `android/` in Android Studio, install/run the app on the phone, choose the PC, and send a short text.

The hardware pairing and port configuration are required; the source code alone cannot establish the PC's OS-specific Bluetooth serial endpoint.

## 9. What the pull request changed

The PR was created from a new branch based on `main`. It adds the Android Gradle setup, app manifest and activity, Python receiver, dependency/config example files, protocol and setup docs, and a README rewritten to describe what is implemented. The existing `.gitignore` already covered local config and Android/Python build artifacts, so it did not need changes.

The files were added and committed to the feature branch, then PR #1 was opened against `main`. No merge was performed.

## 10. Build and manually verify it yourself

I did not run an Android build or a Bluetooth hardware check while preparing PR #1. To study and verify locally:

1. Open the `android/` folder in Android Studio and allow Gradle sync.
2. Build/run the app on an Android device with Bluetooth.
3. Pair that phone with the PC first.
4. Start the desktop receiver with its configured port.
5. Share plain text into LeanClip or type a short message and press **Send to PC**.
6. Confirm the receiver reports a copy and paste into a harmless text field on the PC.
7. Try a multi-line and non-ASCII message, then try a message over the 10 MiB cap.
8. Stop the receiver and send again to see the Android error path.

Use paired devices you control. A successful Android build does not prove that every Windows adapter, Linux BlueZ setup, or vendor ROM exposes SPP the same way.

## 11. What is not in this first implementation

PR #1 is a working one-way text path, not the entire original roadmap. It does not implement HID keyboard mode, PC-to-phone clipboard sync, a persistent Android connection, background clipboard monitoring, automatic startup services, or Bluetooth reconnect management. Those should be added as separate steps with device-level verification.

