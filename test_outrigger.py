"""Synthetic fixtures only. No lab files required."""
import contextlib
import io
from pathlib import Path
import struct
import tempfile
import unittest

import h5py
import numpy as np

import outrigger as o


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name) / "sample"

    def fixture(self):
        with h5py.File(self.p, "w") as data:
            m = data.create_group("index_map")
            m["freq"] = np.array([(800,), (799,), (798,)], dtype=[("centre", "f8")])
            m["prod"] = np.array([(1, 1), (0, 1), (0, 0)],
                                 dtype=[("input_a", "<u2"), ("input_b", "<u2")])
            dtype = [("r", "<f4"), ("i", "<f4")]
            vis = np.zeros((2, 3, 3), dtype=dtype)
            vis["r"][1, :, 0] = [100, 0, 2]
            vis["r"][1, :, 2] = 8
            data["vis"] = vis
            gain = np.zeros((2, 3, 2), dtype=dtype)
            gain["r"][1, :2, 1] = 3
            gain["i"][1, :2, 1] = 4
            data["gain_coeff"] = gain
            data["gain_exp"] = np.array([[0, 0], [0, 1]])

    def test_explicit_map_and_complex_gain(self):
        self.fixture()
        freq, raw, g, db = o.spectrum(self.p, 1, 1)
        np.testing.assert_equal(freq, [800, 799, 798])
        np.testing.assert_equal(raw, [100, 0, 2])
        np.testing.assert_equal(g, [10, 10, 0])
        np.testing.assert_allclose(db, [0, np.nan, np.nan], atol=1e-12)

    def test_packed_layout(self):
        self.assertEqual(o._auto_index({}, 15, 16, 136, True), 135)
        self.assertEqual(o._auto_index({}, 2, 16, 136, True), 31)
        with self.assertRaises(ValueError):
            o._auto_index({}, 0, 16, 134, True)

    def test_forced_gain_time(self):
        self.fixture()
        self.assertTrue(np.isnan(o.spectrum(self.p, 1, 1, gain_time=0)[3]).all())

    def test_bad_axes(self):
        self.fixture()
        for ch, time in [(-1, 1), (2, 1), (0, -1), (0, 2)]:
            with self.assertRaises(ValueError):
                o.spectrum(self.p, ch, time)

    def test_missing_or_ambiguous_auto(self):
        for prod in [np.array([[0, 0], [0, 0]]), np.array([[1, 1], [1, 0]])]:
            with self.assertRaises(ValueError):
                o._auto_index({"prod": prod}, 0, 2, 2, False)
        with self.assertRaises(ValueError):
            o._auto_index({}, 0, 2, 3, False)

    def test_power(self):
        for endian, prefix in [("little", "<"), ("big", ">")]:
            self.p.write_bytes(struct.pack(prefix + "i", -134) * 2048)
            blocks = list(o.power_counts(self.p, endian))
            self.assertEqual([len(b) for b in blocks], [1024, 1024])
            self.assertEqual(blocks[1][0], -134)

    def test_headers_csv(self):
        self.p.write_bytes((bytes(4) + struct.pack("<I", 9123) + bytes(1048)) * 2)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            o.main(["headers", str(self.p)])
        self.assertEqual(buf.getvalue().splitlines()[1:], ["0,9123", "1,9123"])

    def test_empty_and_incomplete(self):
        for length in [0, 1, 1057, 4097]:
            self.p.write_bytes(bytes(length))
            with self.assertRaises(ValueError):
                list(o.frame_words(self.p))
            with self.assertRaises(ValueError):
                list(o.power_counts(self.p, "little"))
