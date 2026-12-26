# LeanClip wire protocol

The current implementation supports one-way Android-to-PC text transfer over Bluetooth Classic RFCOMM/SPP.

## Connection

The Android app connects to a previously bonded device using the standard SPP UUID `00001101-0000-1000-8000-00805F9B34FB`. The PC exposes an incoming Bluetooth serial port and the receiver opens that port with pySerial. OS Bluetooth pairing and the platform's encrypted/authenticated link provide device authentication; LeanClip adds no account, shared password, bearer token, or application-level handshake.

## Message frame

Each connection carries one message:

| Offset | Size | Meaning |
| --- | ---: | --- |
| 0 | 4 bytes | Unsigned payload length, big-endian |
| 4 | length bytes | UTF-8 text |

The receiver accepts payloads from 1 byte through 10 MiB. It decodes strict UTF-8 and replaces the desktop clipboard contents. A malformed length closes the connection because the next frame boundary cannot be determined. Invalid UTF-8 is discarded.

## Data handling

Text is held in memory while sending/receiving and then copied into the PC clipboard. The receiver does not write message contents or device addresses to logs. No network service or cloud relay is involved. Anyone who can connect through the paired Bluetooth serial endpoint can send a clipboard update; unpair devices that should no longer be trusted.
