import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import inspect_vdif


# Synthetic frame headers cross-checked with Baseband 4.3.0.
FIRST = struct.pack("<4I", 0x21, 0x30000022, 0x21000010, 0x8C0B0137) + bytes(112)
SECOND = struct.pack("<4I", 0x80000021, 0x30000022, 0x21000010, 0x8C0C0137) + bytes(112)


def frame(channels_log2, bits, complex_data, data_bytes, station=0x0137):
    """One standard-header frame with the given data layout and a zero data array."""
    layout = (1 << 29) | (channels_log2 << 24) | ((32 + data_bytes) // 8)
    source = (complex_data << 31) | ((bits - 1) << 26) | station
    return struct.pack("<8I", 0x21, 0x30000022, layout, source, 0, 0, 0, 0) + bytes(data_bytes)


class HeaderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "recording.vdif"

    def _write(self, raw):
        self.path.write_bytes(raw)
        return self.path

    def test_physical_frame_and_thread(self):
        self.path.write_bytes(FIRST + SECOND)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inspect_vdif.main([str(self.path), "--frame", "1"])
        self.assertEqual(json.loads(buf.getvalue()), {
            "frame_index": 1, "byte_offset": 128, "frame_count": 2, "frame_bytes": 128,
            "header_bytes": 32, "data_bytes": 96, "version": 1, "extended_data_version": 0,
            "invalid_data": True, "reference_epoch": 48, "seconds_from_epoch": 33,
            "frame_in_second": 34, "station_id": 311, "station": 311, "thread_id": 12,
            "channels": 2, "bits_per_component": 4, "complex_data": True,
            "samples_per_frame": 48, "warnings": [],
        })
        first = inspect_vdif.inspect_frame(self.path)
        self.assertFalse(first["invalid_data"])
        self.assertEqual(first["thread_id"], 11)
        self.assertEqual(self.path.read_bytes(), FIRST + SECOND)

    def test_legacy(self):
        self.path.write_bytes(struct.pack("<I", 0x40000021) + FIRST[4:])
        result = inspect_vdif.inspect_frame(self.path)
        self.assertEqual(result["header_bytes"], 16)
        self.assertEqual(result["data_bytes"], 112)
        self.assertIsNone(result["extended_data_version"])
        self.assertEqual(result["seconds_from_epoch"], 33)

    def test_extended_version(self):
        self.path.write_bytes(struct.pack("<8I", 0x21, 0x30000022, 0x21000081,
                                          0x8C0B0137, 0x03000000, 0xACABFEED, 0, 0)
                              + bytes(1000))
        result = inspect_vdif.inspect_frame(self.path)
        self.assertEqual(result["extended_data_version"], 3)
        self.assertEqual(result["frame_bytes"], 1032)

    def test_outrigger_frame_size_and_station_characters(self):
        # 32-byte header, 1,024 data bytes: 1,024 channels of 4-bit complex samples.
        self.path.write_bytes(frame(10, 4, True, 1024, station=18242) * 2)
        result = inspect_vdif.inspect_frame(self.path, 1)
        self.assertEqual(result["frame_bytes"], 1056)
        self.assertEqual(result["header_bytes"], 32)
        self.assertEqual(result["data_bytes"], 1024)
        self.assertEqual(result["samples_per_frame"], 1)
        self.assertEqual(result["station_id"], 18242)
        self.assertEqual(result["station"], "GB")

    def test_station_number(self):
        # Two characters need a first byte from "0" up and a printable second byte.
        for station, text in [(0x3020, "0 "), (0x7E7E, "~~"), (0x2F41, 0x2F41),
                              (0x4107, 0x4107), (0x7F41, 0x7F41), (0, 0)]:
            self.path.write_bytes(frame(0, 2, False, 8, station=station))
            self.assertEqual(inspect_vdif.inspect_frame(self.path)["station"], text)

    def test_samples_per_frame(self):
        # (log2 channels, bits, complex, data bytes) and the samples that fit.
        # Baseband 4.3.0 gives the same counts except for 20-bit complex data, where
        # the specification puts one sample in two words (figure 14).
        for layout, samples in [((0, 2, False, 8000), 32000), ((0, 3, False, 80), 200),
                                ((0, 3, True, 80), 100), ((0, 20, False, 80), 20),
                                ((0, 20, True, 80), 10), ((3, 2, False, 8000), 4000),
                                ((2, 8, True, 64), 8), ((4, 16, False, 64), 2)]:
            with self.subTest(layout=layout):
                self.path.write_bytes(frame(*layout))
                self.assertEqual(inspect_vdif.inspect_frame(self.path)["samples_per_frame"],
                                 samples)
        # Section 9 defines several channels only for bit counts that are powers of 2.
        for layout in [(1, 3, False, 80), (2, 12, True, 64)]:
            with self.subTest(layout=layout):
                self.path.write_bytes(frame(*layout))
                self.assertIsNone(inspect_vdif.inspect_frame(self.path)["samples_per_frame"])

    def test_invalid_frame_index(self):
        self.path.write_bytes(FIRST)
        for index in (-1, 1):
            with self.assertRaises(ValueError):
                inspect_vdif.inspect_frame(self.path, index)

    def test_bad_length(self):
        for raw in [b"", bytes(32), FIRST[:18], FIRST[:-1], FIRST + b"x"]:
            with self.subTest(prefix=raw[:16], size=len(raw)):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    inspect_vdif.inspect_frame(self.path)

    def test_unassigned_bits_and_version_warn(self):
        unassigned = FIRST[:7] + b"\xc0" + FIRST[8:]
        version = FIRST[:11] + b"\xe1" + FIRST[12:]
        plain = inspect_vdif.inspect_frame(self._write(FIRST))
        result = inspect_vdif.inspect_frame(self._write(unassigned))
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("word 1", result["warnings"][0])
        self.assertEqual({**result, "warnings": []}, {**plain, "reference_epoch": 0})
        result = inspect_vdif.inspect_frame(self._write(version))
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("version 7", result["warnings"][0])
        self.assertEqual({**result, "warnings": []}, {**plain, "version": 7})
        both = unassigned[:11] + b"\xe1" + unassigned[12:]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inspect_vdif.main([str(self._write(both + both)), "--frame", "1"])
        self.assertEqual(len(json.loads(buf.getvalue())["warnings"]), 2)

    def test_inconsistent_header(self):
        self.path.write_bytes(FIRST + SECOND[:8] + b"\x0f" + SECOND[9:])
        with self.assertRaisesRegex(ValueError, "layout"):
            inspect_vdif.inspect_frame(self.path, 1)
