# Legacy outrigger diagnostics

Offline tools for inspecting saved WVU RAIL outrigger measurements. Use these for a quick look at correlator spectra, saved power counts or recorded frame headers. For raw ADC snapshots and clock diagnostics, see [rawice](https://github.com/WVURAIL/rawice/tree/fixes). For the corrected telescope cost and detection-rate model, see the [FRB array optimization project](https://github.com/WVURAIL/Optimization-of-Radio-Array-Telescopes-to-Search-for-Fast-Radio-Bursts/tree/fixes).

## Set up and test

Use Python 3.12 in a virtual environment. Run from this directory.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python outrigger.py --help
```

Tests generate small HDF5 and binary fixtures and need no instruments. A separate check on a 2019 recording matched the product map, raw samples and relative gain calculation for three integrations. This checks the file layout and calculation. Scientific use still needs an independent reference spectrum and calibration. Keep data, exported tables and notebook outputs outside this repository.

## Read a saved correlator spectrum

```sh
python outrigger.py spectrum example.h5 --input 1 --time 8
```

Time and input are zero-based indices. The tool reads one spectrum from `vis[time, frequency, product]`. It selects the requested autocorrelation from `index_map/prod`, using either integer pairs or fields named `input_a` and `input_b`. Use `--packed` only after confirming row-major upper-triangle ordering, including the diagonal. This overrides the map and matches the legacy 16-input, 136-product convention.

Frequency values retain the source units from `index_map/freq` field `centre`. The gain tables are `gain_coeff[time, frequency, input]` and `gain_exp[time, input]`. Visibility and coefficient values can be complex or stored as paired `r` and `i` fields.

CSV on standard output gives the raw real and imaginary components, gain magnitude and a relative power diagnostic. Let `G = abs(gain_coeff) * 2**gain_exp`. The diagnostic is `10 log10(abs(vis) / G²)`. Invalid or zero values yield NaN. This uses the magnitude squared of complex gain and matches gain time to visibility time by default. The old notebooks divided by the square of the complex coefficient and used gain integration 1. Use `--gain-time 1` only if that integration is appropriate. Expect differences where gain phase or time matters. The result has no absolute flux calibration.

## Inspect existing binary records

```sh
python outrigger.py power counts.bin --endian little
python outrigger.py headers frames.bin
```

- **Power** reads 1,024 signed 32-bit counts per saved integration with explicit byte order. It does not repeat the old receiver's power integration or assume a physical unit.
- **Headers** reads bytes 4 through 7 as an unsigned little-endian word from each 1,056-byte record with a 32-byte header and 1,024-byte payload. Use only for this exact saved format. This is a diagnostic word, not a full VDIF interpretation.

Both commands reject empty files and incomplete trailing records. They never open a network socket or interact with hardware. Inspect only trusted local files. Redirect standard output to a separate working directory if you want a table.

## Provenance

This implementation was written from the measurement conventions in WVU RAIL's archived six-metre dish notebooks (`check_6m_data` family and `power.ipynb`), the recorded frame exploration (`vdif.ipynb`) and the acquisition examples (`receive.c`, `receive.h`, `test_soc.py`). Original notebooks, authorship records, hardware settings and run data stay in the lab archive. This repository contains the offline implementation and synthetic tests. Contact the lab about attribution and permission before distributing any of the archived material.
