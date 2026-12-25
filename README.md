# ClipBridge

Offline, zero-internet clipboard and text transfer between Android and PC (Windows and Linux) over standard built-in Bluetooth  no cloud relay, no extra USB dongle, and minimal RAM usage.

> **Status:** Early design and prototyping. Both transfer modes below are planned inside this repository so the simpler approach can be validated first without reorganizing the project.
>
> ## Design Goals
>
> - **100% offline:** Uses Classic Bluetooth directly between paired devicesno internet, no account, and no router required.
> - - **No extra hardware:** Works with built-in laptop Bluetooth radios.
>   - - **No PC admin rights required:** Runs strictly in user space (or requires no PC software at all in HID mode).
>     - - **Low-end hardware friendly:** Avoids heavy desktop frameworks, web wrappers, and Electron runtimes.
>       - - **Modular transport:** Keeps Android accessory (HID) mode and the optional RFCOMM/SPP receiver decoupled inside one repo.
>        
>         - ## Planned Transfer Modes
>        
>       - | Mode | Direction | Laptop Software | Footprint | Best For | Trade-Offs |
>       - | :--- | :--- | :--- | :--- | :--- | :--- |
>       - | **Mode A: HID Accessory** | Phone  PC | **None** (native OS pairing) | 0 MB | Quick plain-text drops with zero PC setup | One-way only; types into the active cursor; slower on long blocks; layout/Unicode quirks possible |
> | **Mode B: RFCOMM / SPP Bridge** | Phone  PC | Tiny headless Python daemon (optional native port later) | A few MB RAM | True clipboard sync, UTF-8/non-ASCII text, links, code snippets | Needs background receiver on PC and message framing logic |
>
> *(For frequent images, screenshots, or large files, Classic Bluetooth throughput is a poor fituse USB or an offline local Wi-Fi link instead.)*
>
> ## Reference Target Environment
>
> | Role | Device / OS | Notes |
> | :--- | :--- | :--- |
> | **Phone** | Samsung Galaxy A13 4G (Exynos 850, 4 GB RAM)  Android | Package ID: `io.github.safayatibrahim.clipbridge` |
> | **Laptop (Windows)** | ASUS E202SA (Intel Celeron N3050, 4 GB DDR3 RAM)  Windows 10 Pro | Low-RAM headless background receiver via `pythonw.exe` |
> | **Laptop (Linux)** | ASUS E202SA  Linux Mint Debian Edition (LMDE) | BlueZ D-Bus (`org.bluez.Profile1`) + `xclip`/`wl-copy` |
>
> ## Repository Structure
>
> ```text
clipbridge/
 android/          # Android app (HID accessory mode, RFCOMM client, Share Sheet / QS tile)
  desktop/          # Optional Mode B receiver (Python MVP, OS startup units, future native port)
      python/       # Cross-platform RFCOMM listener & config.example.json
          service/      # Windows startup helper & Linux systemd --user unit
              native/       # Optional future C / Go / Rust binary
               docs/             # Wire protocol spec, Android permissions, and desktop setup notes
               ```

               ## Protocol Baseline (Mode B  RFCOMM / SPP)

               - **Transport:** Classic Bluetooth RFCOMM using the standard Serial Port Profile (SPP) UUID: `00001101-0000-1000-8000-00805F9B34FB`.
               - **Framing:** 4-byte unsigned big-endian byte-length prefix (`!I`) followed by a UTF-8 payload, preventing multi-paragraph pastes from splitting across `recv()` calls.
               - **Sanity Cap:** Reject oversized headers (e.g., > 10 MB) before allocating buffers.
               - **Echo-Loop Prevention:** Track the SHA-256 hash of the last received clipboard text and ignore local clipboard changes matching that hash during two-way sync.
               - **Reconnect Handling:** Retry with short backoff when Bluetooth drops during sleep or out-of-range transitions.
               - **Authentication:** Rely on standard OS-level Bluetooth pairing so arbitrary nearby devices cannot write to the clipboard.

               ## Getting Started (Planned Workflow)

               ### Clone the Repository

               ```bash
               git clone [https://github.com/safayatibrahim/clipbridge.git](https://github.com/safayatibrahim/clipbridge.git)
               cd clipbridge
               ```

               ### Desktop Receiver Prerequisites (Mode B Only)

               - **Common:** Python 3 with `pyperclip` (and optionally `pyserial` on Windows if using a virtual Bluetooth COM port instead of raw `socket.AF_BLUETOOTH` / `socket.BTPROTO_RFCOMM`).
               - **Windows 10 Pro:**
                 - Copy `desktop/python/config.example.json` to `config.local.json` and add your local adapter details (never committed).
                   - Run silently at login via `pythonw.exe` inside `shell:startup`.
                     - In **Device Manager**, disable *"Allow the computer to turn off this device to save power"* on the Bluetooth adapter to stop idle disconnects.
                     - **Linux / LMDE:**
                       - Register SPP through BlueZ's D-Bus `org.bluez.Profile1` interface (the legacy `rfcomm` CLI tool is deprecated).
                         - Install a clipboard backend matching your session (`xclip` or `xsel` on X11; `wl-copy` on Wayland).
                           - Run as a `systemd --user` service to avoid root privileges.

                           ### Quick Bench Test (Before Building the Android App)

                           Pair your phone and laptop via standard OS Bluetooth settings, test incoming text using a serial Bluetooth terminal app (e.g., *Serial Bluetooth Terminal* on Android) against a temporary newline-delimited read loop, then switch to 4-byte length-prefixed framing once the Android sender is ready.

                           ## Known OS Constraints

                           - **Android 10+ (API 29+) background clipboard blocking:** Background apps cannot silently read the clipboard. Supported trigger options in order of cleanliness:
                             1. **One-tap Share Sheet target / Quick Settings tile / notification action** *(recommended default  zero hacks)*.
                               2. **Custom active keyboard (IME)** *(system-allowed, higher UI friction)*.
                                 3. **ADB / Shizuku log-overlay workaround** *(optional advanced experiment only; manufacturer-dependent and carries elevated shell/log security exposure)*.
                                 - **Android 12+ (API 31+) Bluetooth permissions:** Requires runtime `BLUETOOTH_CONNECT` and `BLUETOOTH_ADVERTISE` (alongside legacy `BLUETOOTH` / `BLUETOOTH_ADMIN` capped at API 30).
                                 - **Android 9+ (API 28+) `BluetoothHidDevice`:** Native HID support varies across vendor ROMs and may behave differently with non-ASCII input or keyboard layouts.

                                 ## Security & Privacy

                                 - Local paired Bluetooth only  no analytics, remote endpoints, or cloud storage.
                                 - Keep device MAC addresses, test payloads, and local overrides inside `*.local.*` files covered by `.gitignore`.
                                 - Treat any future ADB / `READ_LOGS` / Shizuku automation strictly as opt-in.

                                 ## Roadmap

                                 - [ ] Document wire protocol (`docs/protocol.md`) and test raw RFCOMM/SPP connectivity on Windows 10 Pro and LMDE.
                                 - [ ] Prototype Mode A (Android `BluetoothHidDevice` keyboard sender) to test real-world reliability on Galaxy A13 4G.
                                 - [ ] Implement Mode B Python desktop receiver with 4-byte UTF-8 framing, SHA-256 echo guard, and reconnect backoff.
                                 - [ ] Build Android Share Sheet (`ACTION_SEND`) and Quick Settings tile (`TileService`) triggers.
                                 - [ ] Add two-way sync (PC  Phone) and OS auto-start helpers (`shell:startup` and `systemd --user`).
                                 - [ ] Evaluate an optional native desktop receiver rewrite (C, Go, or Rust) if even lower idle memory usage is desired.

                                 ## License

                                 MIT License  see [`LICENSE`](LICENSE).
                                 
