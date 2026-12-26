# LeanClip

LeanClip sends text and individual files from Android to a paired Windows or Linux PC over Bluetooth Classic. The Android app and Python serial-port receiver work offline and require no account, internet connection, or cloud relay.

## Components

- **Android app** (`android/`): choose a paired device, paste or type text, or share text or one file into LeanClip; press **Send to PC**.
- **Desktop receiver** (`desktop/python/`): receives text and files from an incoming Bluetooth serial port, updates the desktop clipboard, and saves files in `Documents/LeanClip`.
- **Protocol and setup**: see [protocol](docs/protocol.md) and [platform setup](docs/setup.md).

## Quick start

1. Pair the phone and PC using their normal Bluetooth settings.
2. Configure an incoming Bluetooth serial port on the PC. Use its port name, such as `COM5` on Windows or `/dev/rfcomm0` on Linux.
3. Install Python 3 and receiver dependencies:
   ```sh
   python -m pip install -r desktop/python/requirements.txt
   ```
4. Copy `desktop/python/config.example.json` to `config.local.json` and set the port.
5. Start the receiver:
   ```sh
   python desktop/python/leanclip_receiver.py --config config.local.json
   ```
6. Open `android/` in Android Studio, run the `app` configuration on a paired Android device, choose the PC, and send text or a file. Apps can also share content to LeanClip.

The receiver must be running before sending. See [docs/setup.md](docs/setup.md) for pairing and port setup.

## Android build

Open `android/` in Android Studio and allow Gradle sync. The project targets Android 8.0/API 26 and later. Android 12+ asks for Bluetooth connection permission. Pair the PC from Android system settings before using the app.

## Protocol and trust

The phone connects using the standard SPP UUID and sends a four-byte big-endian UTF-8 byte length followed by the text payload. The receiver rejects empty or greater-than-10-MiB frames. OS Bluetooth pairing and link security authenticate the peer; LeanClip does not create or store passwords, account credentials, API keys, or tokens. Anyone still paired and able to access the serial endpoint can update the PC clipboard, so remove devices from the OS pairing list when they should no longer be trusted.

Messages are held in memory in transit. The receiver copies text to the PC clipboard and retains text locally for four hours; shared files are saved in `Documents/LeanClip`. Local port/device configuration stays in ignored `config.local.json` files.

## Current scope

Implemented: Android-to-PC text and single-file send, explicit paste from the Android clipboard, Python serial receiver, UTF-8 framing, payload cap, four-hour local text history, and local configuration. The Windows clipboard itself exposes one current item; LeanClip retains older text entries in local app data rather than injecting them into Windows' Win+V history.

Not implemented yet: PC-to-phone sync, background clipboard monitoring, HID keyboard mode, automated service installation, and reconnect management. LeanClip uses an explicit send action on Android; it never reads the clipboard silently in the background.

## License

MIT. See [LICENSE](LICENSE).
