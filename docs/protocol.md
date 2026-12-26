# LeanClip wire protocol

The current implementation supports Android-to-PC text and single-file transfer over Bluetooth Classic RFCOMM/SPP.

## Connection

The Android app connects to a previously bonded device using the standard SPP UUID `00001101-0000-1000-8000-00805F9B34FB`. The PC exposes an incoming Bluetooth serial port and the receiver opens that port with pySerial. OS Bluetooth pairing and the platform's encrypted/authenticated link provide device authentication; LeanClip adds no account, shared password, bearer token, or application-level handshake.

## Message frame

Each connection carries one message. The four-byte big-endian prefix is the payload size in bytes and is followed by at most 10 MiB.

New app versions send a typed payload:

| Offset | Size | Meaning |
| --- | ---: | --- |
| 0 | 4 bytes | Unsigned payload length, big-endian |
| 4 | 4 bytes | `LCP1` message marker |
| 8 | 1 byte | `T` for text or `F` for a file |
| 9 | remaining bytes | UTF-8 text, or file metadata and content |

For files, the remaining bytes start with a 2-byte big-endian UTF-8 filename length, then that many filename bytes, then the file contents. Legacy clients that send raw UTF-8 text without the marker remain supported.

Text replaces the current desktop clipboard item and is retained in LeanClip's local history for four hours. LeanClip clears the current clipboard item at expiry only if it has not since been replaced. Windows' native clipboard is a single current item; older entries are retained by LeanClip in its local application data, not inserted into Windows' Win+V history. Shared files are saved in `Documents/LeanClip`; filenames are reduced to safe basenames and collisions receive a numeric suffix.

A malformed length closes the connection because the next frame boundary cannot be determined. Invalid UTF-8 is discarded.

## Data handling

Text is held in memory while sending/receiving, copied to the PC clipboard, and retained locally for four hours. The receiver does not write message contents or device addresses to logs. Shared files are written to the user's Documents folder. No network service or cloud relay is involved. Anyone who can connect through the paired Bluetooth serial endpoint can send a clipboard update or file; unpair devices that should no longer be trusted.
