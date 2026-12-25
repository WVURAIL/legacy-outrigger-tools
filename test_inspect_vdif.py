import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import inspect_vdif


# Synthetic frame headers cross-checked with Baseband 4.2.0.
FIRST = struct.pack("<4I", 0x21, 0x30000022, 0x21000010, 0x8C0B0137) + bytes(112)
SECOND = struct.pack("<4I", 0x80000021, 0x30000022, 0x21000010, 0x8C0C0137) + bytes(112)


class HeaderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "recording.vdif"

    def test_physical_frame_and_thread(self):
        self.path.write_bytes(FIRST + SECOND)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inspect_vdif.main([str(self.path), "--frame", "1"])
        self.assertEqual(json.loads(buf.getvalue()), {
            "frame_index": 1, "byte_offset": 128, "frame_count": 2, "frame_bytes": 128,
            "header_bytes": 32, "version": 1, "extended_data_version": 0,
            "invalid_data": True, "reference_epoch": 48, "seconds_from_epoch": 33,
            "frame_in_second": 34, "station_id": 311, "thread_id": 12,
            "channels": 2, "bits_per_component": 4, "complex_data": True,
        })
        first = inspect_vdif.inspect_frame(self.path)
        self.assertFalse(first["invalid_data"])
        self.assertEqual(first["thread_id"], 11)
        self.assertEqual(self.path.read_bytes(), FIRST + SECOND)

    def test_legacy(self):
        self.path.write_bytes(struct.pack("<I", 0x40000021) + FIRST[4:])
        result = inspect_vdif.inspect_frame(self.path)
        self.assertEqual(result["header_bytes"], 16)
        self.assertIsNone(result["extended_data_version"])
        self.assertEqual(result["seconds_from_epoch"], 33)

    def test_extended_version(self):
        self.path.write_bytes(struct.pack("<8I", 0x21, 0x30000022, 0x21000081,
                                          0x8C0B0137, 0x03000000, 0xACABFEED, 0, 0)
                              + bytes(1000))
        result = inspect_vdif.inspect_frame(self.path)
        self.assertEqual(result["extended_data_version"], 3)
        self.assertEqual(result["frame_bytes"], 1032)

    def test_invalid_frame_index(self):
        self.path.write_bytes(FIRST)
        for index in (-1, 1):
            with self.assertRaises(ValueError):
                inspect_vdif.inspect_frame(self.path, index)

    def test_bad_length_reserved_bits_or_version(self):
        for raw in [b"", bytes(32), FIRST[:18], FIRST[:-1], FIRST + b"x",
                    FIRST[:7] + b"\xc0" + FIRST[8:], FIRST[:11] + b"\xe1" + FIRST[12:]]:
            with self.subTest(prefix=raw[:16], size=len(raw)):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    inspect_vdif.inspect_frame(self.path)

    def test_inconsistent_header(self):
        self.path.write_bytes(FIRST + SECOND[:8] + b"\x0f" + SECOND[9:])
        with self.assertRaisesRegex(ValueError, "layout"):
            inspect_vdif.inspect_frame(self.path, 1)
