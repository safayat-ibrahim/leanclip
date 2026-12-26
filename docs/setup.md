# Setup notes

## Windows

1. Pair the phone and PC in Windows Bluetooth settings.
2. In the Bluetooth device's **More Bluetooth settings → COM Ports**, identify the incoming port (for example, COM5). Use the incoming port in `config.local.json`.
3. Install Python 3 and dependencies: `python -m pip install -r desktop/python/requirements.txt`.
4. Copy `desktop/python/config.example.json` to `config.local.json` and update `port`.
5. Start the receiver with `python desktop/python/leanclip_receiver.py --config config.local.json`. Keep it running while sending. Received text replaces the current clipboard item and LeanClip retains it for four hours in local app data. Shared files are saved in `Documents/LeanClip`.

## Linux

1. Pair the phone with the PC using the desktop Bluetooth settings.
2. Install BlueZ, Python 3, and dependencies from `desktop/python/requirements.txt`.
3. Register the SPP UUID with BlueZ's ProfileManager and bind the resulting RFCOMM channel to a serial device. BlueZ configuration differs across distributions and desktop managers; a common manual setup is `sudo rfcomm bind 0 <PHONE_MAC> 1`, if the distro still ships the rfcomm utility and the paired phone exposes SPP on channel 1. This creates `/dev/rfcomm0`; use that path in `config.local.json`. Prefer a user-managed BlueZ profile on systems where the legacy utility is unavailable.
4. Ensure the logged-in user can read/write the RFCOMM device, then start the receiver as that user.

The phone MAC address and local port belong in local configuration only. Do not commit real device values.

## Android

Install [Android Studio](https://developer.android.com/studio), then open **More Actions → SDK Manager**. In **SDK Platforms**, install **Android 15 / API 35**. In **SDK Tools**, install **Android SDK Build-Tools 35.0.0**, **Android SDK Platform-Tools**, and **Android SDK Command-line Tools (latest)**; apply the changes and accept the licenses.

Open the repository's `android/` directory in Android Studio and run the `app` configuration on an Android 8.0+ device. The project uses Android Gradle Plugin 8.7.3, which requires Gradle 8.9 and JDK 17 or newer. Android Studio includes a compatible JDK; select it under **Settings → Build, Execution, Deployment → Build Tools → Gradle → Gradle JDK**. Pair the PC in Android system Bluetooth settings before opening LeanClip. Android 12+ asks for Nearby devices/Bluetooth connection permission. The app offers a manual text field, an explicit **Paste from clipboard** button, and Android Share support for text and individual files. It does not read the system clipboard in the background.
