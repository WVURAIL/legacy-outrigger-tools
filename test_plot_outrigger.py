"""Small, synthetic tests for the optional diagnostic plots."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

import h5py
import numpy as np

import outrigger
import plot_outrigger as plots


class PlotChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "synthetic"

    def fixture(self):
        with h5py.File(self.path, "w") as f:
            m = f.create_group("index_map")
            m["freq"] = np.array([(3,), (2,), (1,)], dtype=[("centre", "f8")])
            m["prod"] = np.array([[1, 1], [0, 1], [0, 0]])
            vis = np.ones((3, 3, 3), complex)
            vis[1:, :, 0] = [[100, 1, 0], [400, 4, np.nan]]
            f["vis"] = vis
            f["gain_coeff"] = np.full((3, 3, 2), 3+4j)
            f["gain_exp"] = np.array([[0, 0], [0, 1], [0, 2]])

    def test_map_gain_and_time_series(self):
        self.fixture()
        f, db = plots.auto_window(self.path, [1, 0], 1, 2)
        np.testing.assert_equal(f, [3, 2, 1])
        np.testing.assert_allclose(db[1], [[0, -20, np.nan]] * 2, atol=1e-12)
        np.testing.assert_allclose(db[0], -20 * np.log10(5))
        _, fixed = plots.auto_window(self.path, [1], 1, 2, gain_time=1)
        self.assertAlmostEqual(fixed[1][1, 0], 10 * np.log10(4))
        for i in [1, 2]:
            np.testing.assert_equal(fixed[1][i - 1], outrigger.spectrum(self.path, 1, i, 1)[3])

    def test_window_limits(self):
        self.fixture()
        for inputs, start, count in [([], 0, 2), ([1, 1], 0, 2), ([1], -1, 1),
                                     ([1], 0, 0), ([1], 0, 257), ([1], 1, 3)]:
            with self.assertRaises(ValueError):
                plots.auto_window(self.path, inputs, start, count)
        with self.assertRaisesRegex(ValueError, "samples"):
            with h5py.File(self.path, "w") as f:
                f.create_dataset("vis", shape=(256, 8192, 1), dtype=float)
            plots.auto_window(self.path, [0], 0, 256)

    def test_signed_window_and_trailing_fragment(self):
        values = (np.arange(3072) - 2000).astype(">i4")
        self.path.write_bytes(values.tobytes())
        counts = plots.power_window(self.path, "big", 1, 2)
        np.testing.assert_equal(counts, values.reshape(3, 1024)[1:])
        with self.assertRaises(ValueError):
            plots.power_window(self.path, "big", 2, 2)
        self.path.write_bytes(values.tobytes() + b"x")
        with self.assertRaises(ValueError):
            plots.power_window(self.path, "big", 0, 1)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Optional plot dependencies")
    def test_trace_and_shared_scale(self):
        self.fixture()
        f, db = plots.auto_window(self.path, [0, 1], 1, 2)
        fig = plots.plot({"A": db[0], "B": db[1]}, 1, 1, f)
        line = fig.axes[0].lines[1]
        np.testing.assert_equal(line.get_xdata(), [1, 2])
        np.testing.assert_equal(line.get_ydata(), db[1][:, 1])
        a, b = [ax.images[0] for ax in fig.axes[1:3]]
        self.assertEqual(a.get_clim(), b.get_clim())
        self.assertTrue(b.get_array().mask[0, 2])
        with self.assertRaises(ValueError):
            plots.plot({"A": db[0]}, 1, -1, f)
        with self.assertRaises(ValueError):
            plots.plot({"A": np.full_like(db[0], np.nan)}, 1, 1, f)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Optional plot dependencies")
    def test_png_commands_and_no_overwrite(self):
        self.fixture()
        saved = self.path.read_bytes()
        png = self.path.with_suffix(".png")
        args = ["spectrum", str(self.path), str(png), "--inputs", "0", "1",
                "--bin", "1", "--count", "2", "--start", "1"]
        plots.main(args)
        self.assertEqual(self.path.read_bytes(), saved)
        image = png.read_bytes()
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            plots.main(args)
        self.assertEqual(png.read_bytes(), image)
        power = self.path.with_suffix(".bin")
        power.write_bytes(bytes(4096))
        result = self.path.with_name("counts.png")
        plots.main(["power", str(power), str(result), "--endian", "little",
                    "--bin", "0", "--count", "1"])
        self.assertTrue(result.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
