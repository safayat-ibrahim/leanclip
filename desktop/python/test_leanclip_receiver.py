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

        with patch.object(leanclip_receiver.pyperclip, "copy") as copy:
            with patch.object(
                leanclip_receiver,
                "read_exact",
                side_effect=[header, frame, StopIteration()],
            ):
                with self.assertRaises(StopIteration):
                    leanclip_receiver.receive(port)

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


if __name__ == "__main__":
    unittest.main()
