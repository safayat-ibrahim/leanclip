#!/usr/bin/env python3
"""Receive length-prefixed LeanClip messages from a paired Bluetooth serial port."""
from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

import serial
import pyperclip

LOG = logging.getLogger("leanclip")
MAX_PAYLOAD = 10 * 1024 * 1024
HISTORY_RETENTION_SECONDS = 4 * 60 * 60
MESSAGE_MAGIC = b"LCP1"
_clipboard_lock = threading.Lock()
_history_lock = threading.Lock()
_latest_clipboard_entry: str | None = None
_latest_clipboard_version: int | None = None


def _clipboard_version() -> int | None:
    if sys.platform == "win32":
        return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    return None


def history_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "LeanClip" / "clipboard-history.json"


def _read_history(path: Path, now: float) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        entries = json.load(handle)
    if not isinstance(entries, list):
        raise ValueError("clipboard history must contain a JSON list")
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not isinstance(entry.get("received_at"), (int, float))
            or isinstance(entry.get("received_at"), bool)
            or not isinstance(entry.get("text"), str)
        ):
            raise ValueError("clipboard history contains an invalid entry")
    return [entry for entry in entries if 0 <= now - entry["received_at"] < HISTORY_RETENTION_SECONDS]


def _write_history(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(entries, handle, ensure_ascii=False)
    temporary.replace(path)


def _expire_text(entry_id: str, text: str, path: Path) -> None:
    global _latest_clipboard_entry, _latest_clipboard_version
    try:
        now = time.time()
        with _history_lock:
            entries = _read_history(path, now)
            _write_history(path, [entry for entry in entries if entry.get("id") != entry_id])
        with _clipboard_lock:
            version = _clipboard_version()
            unchanged = version == _latest_clipboard_version if version is not None else pyperclip.paste() == text
            if _latest_clipboard_entry == entry_id and unchanged:
                pyperclip.copy("")
                _latest_clipboard_entry = None
                _latest_clipboard_version = None
    except Exception:
        LOG.exception("Could not expire clipboard history entry")


def retain_text(text: str, path: Path | None = None, now: float | None = None) -> None:
    global _latest_clipboard_entry, _latest_clipboard_version
    store = path or history_path()
    received_at = time.time() if now is None else now
    entry_id = uuid4().hex
    with _history_lock:
        entries = _read_history(store, received_at)
        entries.append({"id": entry_id, "received_at": received_at, "text": text})
        _write_history(store, entries)
    with _clipboard_lock:
        pyperclip.copy(text)
        _latest_clipboard_entry = entry_id
        _latest_clipboard_version = _clipboard_version()
    expiry = threading.Timer(HISTORY_RETENTION_SECONDS, _expire_text, (entry_id, text, store))
    expiry.daemon = True
    expiry.start()


def restore_history(path: Path | None = None) -> None:
    global _latest_clipboard_entry, _latest_clipboard_version
    store = path or history_path()
    now = time.time()
    with _history_lock:
        entries = _read_history(store, now)
        _write_history(store, entries)
    if not entries:
        return
    latest = max(entries, key=lambda entry: entry["received_at"])
    with _clipboard_lock:
        if pyperclip.paste() == latest["text"]:
            _latest_clipboard_entry = latest["id"]
            _latest_clipboard_version = _clipboard_version()
        else:
            _latest_clipboard_entry = None
            _latest_clipboard_version = None
    for entry in entries:
        remaining = max(0, HISTORY_RETENTION_SECONDS - (now - entry["received_at"]))
        expiry = threading.Timer(remaining, _expire_text, (entry["id"], entry["text"], store))
        expiry.daemon = True
        expiry.start()


def _documents_directory() -> Path:
    return Path.home() / "Documents" / "LeanClip"


def save_shared_file(name: str, contents: bytes, documents: Path | None = None) -> Path:
    safe_name = Path(name).name
    safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", safe_name).rstrip(" .")
    if not safe_name or safe_name in {".", ".."}:
        safe_name = "shared-file"
    directory = documents or _documents_directory()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / safe_name
    stem, suffix = destination.stem, destination.suffix
    index = 1
    while destination.exists():
        destination = directory / f"{stem} ({index}){suffix}"
        index += 1
    with destination.open("xb") as handle:
        handle.write(contents)
    return destination


def process_payload(
    payload: bytes,
    history: Path | None = None,
    documents: Path | None = None,
    now: float | None = None,
) -> None:
    if payload.startswith(MESSAGE_MAGIC):
        if len(payload) < len(MESSAGE_MAGIC) + 1:
            raise ValueError("incomplete LeanClip message")
        message_type = payload[len(MESSAGE_MAGIC):len(MESSAGE_MAGIC) + 1]
        body = payload[len(MESSAGE_MAGIC) + 1:]
        if message_type == b"T":
            text = body.decode("utf-8", errors="strict")
            if not text:
                raise ValueError("empty text message")
            retain_text(text, history, now)
            LOG.info("Copied and retained %d characters for up to four hours", len(text))
        elif message_type == b"F":
            if len(body) < 2:
                raise ValueError("incomplete file message")
            name_size = int.from_bytes(body[:2], "big")
            if name_size == 0 or len(body) < 2 + name_size:
                raise ValueError("invalid shared file name")
            name = body[2:2 + name_size].decode("utf-8", errors="strict")
            saved = save_shared_file(name, body[2 + name_size:], documents)
            LOG.info("Saved shared file to %s", saved)
        else:
            raise ValueError("unknown LeanClip message type")
        return

    text = payload.decode("utf-8", errors="strict")
    if not text:
        raise ValueError("empty text message")
    retain_text(text, history, now)
    LOG.info("Copied and retained %d characters for up to four hours", len(text))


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


def receive(port: serial.Serial, history: Path | None = None, documents: Path | None = None) -> None:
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
            process_payload(payload, history, documents)
        except UnicodeDecodeError as exc:
            LOG.warning("Discarding invalid UTF-8 payload: %s", exc)
            continue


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
        restore_history()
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
