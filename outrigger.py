"""Read-only diagnostics for archived outrigger measurements. No acquisition."""
import argparse
import csv
import sys
from pathlib import Path

import h5py
import numpy as np


def _complex(values):
    fields = values.dtype.names or ()
    if {"r", "i"}.issubset(fields):
        return values["r"].astype(float) + 1j * values["i"].astype(float)
    if values.dtype.kind not in "cifu":
        raise ValueError("Expected native complex, numeric or r/i fields")
    return values.astype(np.complex128)


def _auto_index(mapping, channel, inputs, count, packed):
    """Read explicit product pairs, or use the original row-major packed layout."""
    if not 0 <= channel < inputs:
        raise ValueError("Input outside gain table")
    if packed:
        if count != inputs * (inputs + 1) // 2:
            raise ValueError("Unexpected upper-triangular product count")
        return channel * inputs - channel * (channel - 1) // 2
    if "prod" not in mapping:
        raise ValueError("Missing product map. Confirm order before using --packed")
    pairs = mapping["prod"][:]
    if pairs.dtype.names and {"input_a", "input_b"}.issubset(pairs.dtype.names):
        pairs = np.column_stack([pairs["input_a"], pairs["input_b"]])
    if pairs.shape != (count, 2) or pairs.dtype.kind not in "iu":
        raise ValueError("Need integer pairs or input_a/input_b product fields")
    hits = np.flatnonzero((pairs[:, 0] == channel) & (pairs[:, 1] == channel))
    if len(hits) != 1:
        raise ValueError("Expected one auto product for the selected input")
    return int(hits[0])


def spectrum(filename, channel, time, gain_time=None, packed=False):
    """Return frequency centres, raw autos, gain magnitudes and relative dB."""
    with h5py.File(filename, "r") as data:
        f, raw, magnitude, db = _auto_rows(data, channel, time, 1, gain_time, packed)
    return f, raw[0], magnitude[0], db[0]


def _auto_rows(data, channel, start, count, gain_time, packed):
    """Read consecutive spectra for one input, optionally using a fixed gain."""
    vis, coeff, exps = data["vis"], data["gain_coeff"], data["gain_exp"]
    ntime, nfreq, nprod = vis.shape
    ngain, bins, inputs = coeff.shape
    if bins != nfreq or exps.shape != (ngain, inputs):
        raise ValueError("Gain dimensions inconsistent with visibility data")
    if count < 1 or start < 0 or start + count > ntime:
        raise ValueError("Integration window outside visibility data")
    times = slice(start, start + count)
    gains = times if gain_time is None else slice(gain_time, gain_time + 1)
    if gains.start < 0 or gains.stop > ngain:
        raise ValueError("Gain integration out of range")
    mapping = data["index_map"]
    frequency = mapping["freq"]["centre"]
    if frequency.shape != (nfreq,):
        raise ValueError("Invalid frequency axis")
    product = _auto_index(mapping, channel, inputs, nprod, packed)
    raw = _complex(vis[times, :, product])
    gain = _complex(coeff[gains, :, channel])
    exponent = np.asarray(exps[gains, channel], dtype=float)[:, None]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        magnitude = np.abs(gain) * np.exp2(exponent)
    if magnitude.shape != raw.shape:
        magnitude = np.broadcast_to(magnitude, raw.shape)
    amplitude = np.abs(raw)
    valid = np.isfinite(magnitude) & (magnitude > 0) & np.isfinite(amplitude) & (amplitude > 0)
    db = np.full(raw.shape, np.nan)
    db[valid] = 10 * np.log10(amplitude[valid]) - 20 * np.log10(magnitude[valid])
    return frequency, raw, magnitude, db


def _blocks(filename, size, start=0):
    """Stream complete fixed-size records, rejecting trailing fragments."""
    with Path(filename).open("rb") as stream:
        length = stream.seek(0, 2)
        if length == 0 or length % size:
            raise ValueError(f"Expected a nonempty file in {size}-byte blocks")
        if not 0 <= start < length // size:
            raise ValueError("Start outside saved records")
        stream.seek(start * size)
        for _ in range(start, length // size):
            block = stream.read(size)
            if len(block) != size:
                raise ValueError("File changed during read")
            yield block


def power_counts(filename, byte_order, start=0):
    """Stream signed 32-bit integration counts without converting to watts."""
    dtype = {"little": "<i4", "big": ">i4"}[byte_order]
    for block in _blocks(filename, 4 * 1024, start):
        yield np.frombuffer(block, dtype=dtype)


def frame_words(filename):
    """Inspect word 1 of each saved 32-byte header plus 1024-byte payload."""
    for frame in _blocks(filename, 1056):
        yield int.from_bytes(frame[4:8], "little")


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    corr = modes.add_parser("spectrum", help="One HDF5 auto spectrum")
    corr.add_argument("file")
    corr.add_argument("--input", type=int, required=True)
    corr.add_argument("--time", type=int, required=True)
    corr.add_argument("--gain-time", type=int, help="Defaults to the selected integration")
    corr.add_argument("--packed", action="store_true", help="Assume packed upper triangle")
    power = modes.add_parser("power", help="Saved 1024-bin integrations")
    power.add_argument("file")
    power.add_argument("--endian", choices=["little", "big"], required=True)
    modes.add_parser("headers", help="Saved 1056-byte records").add_argument("file")
    opt = parser.parse_args(args)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    try:
        if opt.mode == "spectrum":
            f, raw, gain, db = spectrum(opt.file, opt.input, opt.time, opt.gain_time, opt.packed)
            writer.writerow(["frequency_centre", "real", "imag", "gain_magnitude", "relative_db"])
            writer.writerows(zip(f, raw.real, raw.imag, gain, db))
        elif opt.mode == "power":
            writer.writerow(["integration", "bin", "counts"])
            for block, counts in enumerate(power_counts(opt.file, opt.endian)):
                writer.writerows((block, i, value) for i, value in enumerate(counts))
        else:
            writer.writerow(["record", "word_1_uint32_le"])
            writer.writerows(enumerate(frame_words(opt.file)))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
