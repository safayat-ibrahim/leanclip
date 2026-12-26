import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import leanclip_receiver


class FragmentedPort:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.timeout = None

    def read(self, size):
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        return chunk[:size]


class ReceiverTests(unittest.TestCase):
    def test_read_exact_combines_fragmented_reads(self):
        port = FragmentedPort([b"ab", b"cde"])

        self.assertEqual(leanclip_receiver.read_exact(port, 5, timeout=1), b"abcde")

    def test_receive_copies_decoded_frame(self):
        frame = "Hello, \u4e16\u754c".encode("utf-8")
        header = len(frame).to_bytes(4, "big")
        port = FragmentedPort([])

        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "history.json"
            with patch.object(leanclip_receiver.pyperclip, "copy") as copy:
                with patch.object(
                    leanclip_receiver,
                    "read_exact",
                    side_effect=[header, frame, StopIteration()],
                ):
                    with self.assertRaises(StopIteration):
                        leanclip_receiver.receive(port, history=history)
            self.assertEqual(json.loads(history.read_text(encoding="utf-8"))[0]["text"], "Hello, \u4e16\u754c")

        copy.assert_called_once_with("Hello, \u4e16\u754c")

    def test_receive_rejects_invalid_length(self):
        port = FragmentedPort([(leanclip_receiver.MAX_PAYLOAD + 1).to_bytes(4, "big")])

        with self.assertRaisesRegex(ValueError, "invalid frame length"):
            leanclip_receiver.receive(port)

    def test_load_config_rejects_missing_port(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"baudrate": 115200}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "serial 'port'"):
                leanclip_receiver.load_config(path)

    def test_load_config_rejects_invalid_baudrate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"port": "/dev/rfcomm0", "baudrate": 0}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "positive integer"):
                leanclip_receiver.load_config(path)

    def test_expired_history_entries_are_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps([
                {"id": "old", "received_at": 100, "text": "old"},
                {"id": "fresh", "received_at": 101, "text": "fresh"},
            ]), encoding="utf-8")
            with patch.object(leanclip_receiver.pyperclip, "copy"):
                leanclip_receiver.retain_text("new", path, now=101 + 4 * 60 * 60)
            entries = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual([entry["text"] for entry in entries], ["new"])

    def test_file_messages_save_safely_without_overwriting(self):
        payload = leanclip_receiver.MESSAGE_MAGIC + b"F" + (8).to_bytes(2, "big") + b"../a.txt" + b"contents"
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory)
            leanclip_receiver.process_payload(payload, documents=destination)
            leanclip_receiver.process_payload(payload, documents=destination)
            self.assertTrue((destination / "a.txt").is_file())
            self.assertTrue((destination / "a (1).txt").is_file())

    def test_typed_text_message_is_retained_and_copied(self):
        payload = leanclip_receiver.MESSAGE_MAGIC + b"T" + "Hello".encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "history.json"
            with patch.object(leanclip_receiver.pyperclip, "copy") as copy:
                leanclip_receiver.process_payload(payload, history=history, now=123)
            self.assertEqual(copy.call_args.args, ("Hello",))
            entry = json.loads(history.read_text(encoding="utf-8"))[0]
            self.assertEqual(entry["text"], "Hello")
            self.assertEqual(entry["received_at"], 123)

    def test_typed_message_rejects_unknown_kind(self):
        with self.assertRaisesRegex(ValueError, "unknown LeanClip message type"):
            leanclip_receiver.process_payload(leanclip_receiver.MESSAGE_MAGIC + b"X")

    def test_expiration_clears_only_the_current_leanclip_clipboard_item(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            with patch.object(leanclip_receiver.pyperclip, "copy") as copy, \
                    patch.object(leanclip_receiver.pyperclip, "paste", return_value="message"):
                leanclip_receiver.retain_text("message", path, now=100)
                entry_id = leanclip_receiver._latest_clipboard_entry
                leanclip_receiver._expire_text(entry_id, "message", path)
            self.assertIsNone(leanclip_receiver._latest_clipboard_entry)
            self.assertEqual(copy.call_args_list[-1].args, ("",))

    def test_expiration_preserves_a_clipboard_value_replaced_by_the_user(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            with patch.object(leanclip_receiver.pyperclip, "copy") as copy, \
                    patch.object(leanclip_receiver.pyperclip, "paste", return_value="user text"):
                leanclip_receiver.retain_text("message", path, now=100)
                entry_id = leanclip_receiver._latest_clipboard_entry
                leanclip_receiver._expire_text(entry_id, "message", path)
            self.assertEqual(leanclip_receiver._latest_clipboard_entry, entry_id)
            self.assertEqual(copy.call_args_list[-1].args, ("message",))


if __name__ == "__main__":
    unittest.main()
