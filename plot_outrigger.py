"""Plot a short window of saved autocorrelations or power counts as a new PNG."""
import argparse
from itertools import islice
from pathlib import Path

import h5py
import numpy as np

from outrigger import _auto_rows, power_counts


def _check_window(start, count):
    if start < 0 or not 1 <= count <= 256:
        raise ValueError("Choose a nonnegative start and 1 to 256 integrations")


def auto_window(filename, inputs, start, count, gain_time=None, packed=False):
    """Map input numbers to [integration, frequency bin] relative dB arrays."""
    _check_window(start, count)
    if not 1 <= len(inputs) <= 4 or len(set(inputs)) != len(inputs):
        raise ValueError("Select one to four distinct inputs")
    arrays = {}
    with h5py.File(filename, "r") as data:
        _, bins, _ = data["vis"].shape
        if not bins or bins * count * len(inputs) > 2_000_000:
            raise ValueError("Select 1 to 2,000,000 samples across all inputs")
        for channel in inputs:
            freq, _, _, db = _auto_rows(data, channel, start, count, gain_time, packed)
            arrays[channel] = db
    return freq, arrays


def power_window(filename, endian, start, count):
    """Read only the selected complete integrations, preserving signed counts."""
    _check_window(start, count)
    rows = list(islice(power_counts(filename, endian, start), count))
    if len(rows) != count:
        raise ValueError("Integration window extends past the last power record")
    return np.stack(rows)


def plot(arrays, start, bin_index, frequency=None):
    """Show the selected bin over time and one waterfall per input."""
    from matplotlib.figure import Figure

    count, bins = next(iter(arrays.values())).shape
    if not 0 <= bin_index < bins:
        raise ValueError(f"Choose a bin from 0 to {bins - 1}")
    valid = [v[np.isfinite(v)] for v in arrays.values() if np.any(np.isfinite(v))]
    if not valid:
        raise ValueError("No finite samples in the selected window")
    low, high = min(v.min() for v in valid), max(v.max() for v in valid)
    unit = "Signed counts" if frequency is None else "Relative power (dB)"
    title = f"Bin {bin_index}"
    if frequency is not None:
        title += f" at {frequency[bin_index]:g} (source units)"
    times = np.arange(start, start + count)
    fig = Figure(figsize=(9, 2.6 + 2.4 * len(arrays)), layout="constrained")
    trace, *images = fig.subplots(len(arrays) + 1, 1)
    for (label, values), ax in zip(arrays.items(), images):
        trace.plot(times, values[:, bin_index], ".-", label=label)
        ax.set_facecolor("#d6d9df")
        image = ax.imshow(values, origin="lower", interpolation="nearest", aspect="auto",
                          extent=(-0.5, bins - 0.5, start - 0.5, start + count - 0.5),
                          vmin=low, vmax=high, cmap="viridis")
        ax.set(title=label, ylabel="Integration", xlabel="Bin index")
        ax.yaxis.get_major_locator().set_params(integer=True, min_n_ticks=1)
        ax.xaxis.get_major_locator().set_params(integer=True, min_n_ticks=1)
    trace.set(title=title, xlabel="Integration", ylabel=unit,
              xlim=(start - 0.5, start + count - 0.5))
    trace.xaxis.get_major_locator().set_params(integer=True, min_n_ticks=1)
    trace.grid(alpha=0.25)
    if len(arrays) > 1:
        trace.legend(loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    fig.colorbar(image, ax=images, label=unit)
    return fig


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    corr = modes.add_parser("spectrum", help="HDF5 autocorrelations")
    corr.add_argument("--inputs", nargs="+", type=int, required=True)
    corr.add_argument("--packed", action="store_true", help="Assume packed upper triangle")
    corr.add_argument("--gain-time", type=int, help="Use one gain integration throughout")
    power = modes.add_parser("power", help="Saved 1024-bin power integrations")
    power.add_argument("--endian", choices=["little", "big"], required=True)
    for command in (corr, power):
        command.add_argument("file")
        command.add_argument("output", type=Path, help="New .png file")
        command.add_argument("--start", type=int, default=0, help="First integration")
        command.add_argument("--count", type=int, required=True, help="1 to 256 integrations")
        command.add_argument("--bin", type=int, required=True, help="Time series bin index")
    opt = parser.parse_args(args)
    try:
        if opt.output.suffix.lower() != ".png":
            raise ValueError("Output must have a .png extension")
        if opt.mode == "spectrum":
            freq, db = auto_window(opt.file, opt.inputs, opt.start, opt.count,
                                   opt.gain_time, opt.packed)
            fig = plot({f"Input {k}": v for k, v in db.items()}, opt.start, opt.bin, freq)
        else:
            counts = power_window(opt.file, opt.endian, opt.start, opt.count)
            fig = plot({"Power records": counts}, opt.start, opt.bin)
        with opt.output.open("xb") as stream:
            fig.savefig(stream, format="png", dpi=150)
    except ImportError:
        parser.error("Install the plotting dependencies from requirements-plots.txt")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
