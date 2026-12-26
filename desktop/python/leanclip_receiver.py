#!/usr/bin/env python3
"""Receive length-prefixed LeanClip messages from a paired Bluetooth serial port."""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import serial
import pyperclip

LOG = logging.getLogger("leanclip")
MAX_PAYLOAD = 10 * 1024 * 1024


def read_exact(port: serial.Serial, size: int, timeout: float = 30.0) -> bytes | None:
    """Read exactly size bytes, returning None when no complete frame arrives."""
    chunks = bytearray()
    deadline = time.monotonic() + timeout
    while len(chunks) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            if chunks:
                raise TimeoutError("timed out in the middle of a frame")
            return None
        port.timeout = min(1.0, remaining)
        part = port.read(size - len(chunks))
        if part:
            chunks.extend(part)
        elif not chunks:
            return None
    return bytes(chunks)


def receive(port: serial.Serial) -> None:
    while True:
        header = read_exact(port, 4)
        if header is None:
            continue
        size = int.from_bytes(header, "big", signed=False)
        if size == 0 or size > MAX_PAYLOAD:
            LOG.warning("Discarding invalid frame length: %d", size)
            # A malformed frame cannot be resynchronized safely; close the session.
            raise ValueError(f"invalid frame length {size}")
        payload = read_exact(port, size)
        if payload is None:
            raise TimeoutError("timed out while receiving a message")
        try:
            text = payload.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            LOG.warning("Discarding invalid UTF-8 payload: %s", exc)
            continue
        pyperclip.copy(text)
        LOG.info("Copied %d characters to clipboard", len(text))


def load_config(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        config = json.load(handle)
    port = config.get("port")
    if not isinstance(port, str) or not port.strip():
        raise ValueError("config must define a non-empty serial 'port'")
    baudrate = config.get("baudrate", 115200)
    if isinstance(baudrate, bool) or not isinstance(baudrate, int) or baudrate <= 0:
        raise ValueError("config 'baudrate' must be a positive integer")
    config["baudrate"] = baudrate
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.local.json"))
    parser.add_argument("--port", help="override configured serial port (for example COM5 or /dev/rfcomm0)")
    parser.add_argument("--baudrate", type=int, help="override configured baud rate; default 115200")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        config = load_config(args.config)
        port_name = args.port or config["port"]
        if args.baudrate is not None and args.baudrate <= 0:
            raise ValueError("baudrate must be a positive integer")
        baudrate = args.baudrate or config["baudrate"]
        LOG.info("Opening paired Bluetooth serial port %s", port_name)
        with serial.Serial(port_name, baudrate=baudrate, timeout=1) as connection:
            LOG.info("LeanClip receiver ready; waiting for messages")
            receive(connection)
    except KeyboardInterrupt:
        LOG.info("Receiver stopped")
        return 0
    except (OSError, ValueError, serial.SerialException, json.JSONDecodeError) as exc:
        LOG.error("%s", exc)
        return 1
    except Exception as exc:
        LOG.error("Receiver failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
