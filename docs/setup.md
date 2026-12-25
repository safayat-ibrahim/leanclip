# Setup notes

## Windows

1. Pair the phone and PC in Windows Bluetooth settings.
2. In the Bluetooth device's **More Bluetooth settings → COM Ports**, identify the incoming port (for example, COM5). Use the incoming port in `config.local.json`.
3. Install Python 3 and dependencies: `python -m pip install -r desktop/python/requirements.txt`.
4. Copy `desktop/python/config.example.json` to `config.local.json` and update `port`.
5. Start the receiver with `python desktop/python/leanclip_receiver.py --config config.local.json`. Keep it running while sending.

## Linux

1. Pair the phone with the PC using the desktop Bluetooth settings.
2. Install BlueZ, Python 3, and dependencies from `desktop/python/requirements.txt`.
3. Register the SPP UUID with BlueZ's ProfileManager and bind the resulting RFCOMM channel to a serial device. BlueZ configuration differs across distributions and desktop managers; a common manual setup is `sudo rfcomm bind 0 <PHONE_MAC> 1`, if the distro still ships the rfcomm utility and the paired phone exposes SPP on channel 1. This creates `/dev/rfcomm0`; use that path in `config.local.json`. Prefer a user-managed BlueZ profile on systems where the legacy utility is unavailable.
4. Ensure the logged-in user can read/write the RFCOMM device, then start the receiver as that user.

The phone MAC address and local port belong in local configuration only. Do not commit real device values.

## Android

Open the `android/` directory in Android Studio and run the `app` configuration on an Android 8.0+ device. Pair the PC in Android system Bluetooth settings before opening LeanClip. Android 12+ asks for Nearby devices/Bluetooth connection permission. The app offers an Android text Share target and a manual text field. It does not read the system clipboard in the background.
