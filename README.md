# Outrigger tools

Offline tools for a quick look at saved WVU RAIL outrigger measurements: correlator spectra, the power files of the 2018 receiver program and recorded frame headers. For raw ADC snapshots from ICE boards, see [rawice](https://github.com/WVURAIL/rawice). For the model of telescope cost and burst detection rate, see the [FRB array optimization project](https://github.com/WVURAIL/Optimization-of-Radio-Array-Telescopes-to-Search-for-Fast-Radio-Bursts).

## Set up and test

Use Python 3.12 in a virtual environment. Run the commands from this directory.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python outrigger.py --help
```

The tests build their own small HDF5 and binary files. They need no recordings and no hardware. Two plot tests are skipped until the plotting packages are installed. The tests check the file layouts and the arithmetic. The tools apply no flux calibration. Do not commit recordings or outputs to this repository.

## Read a saved correlator spectrum

```sh
python outrigger.py spectrum example.h5 --input 1 --time 8
```

`--input` and `--time` count from zero. The tool reads one spectrum from `vis[time, frequency, product]`. It finds the autocorrelation of the input in `index_map/prod`, which holds either integer pairs or fields named `input_a` and `input_b`. `--packed` ignores that map and takes the products in row-major upper-triangle order with the diagonal included. For 16 inputs that is 136 products. Use it only when you know the file has that order.

Frequencies come from the `centre` field of `index_map/freq` and keep the units of the file. The gain tables are `gain_coeff[time, frequency, input]` and `gain_exp[time, input]`. Visibilities and gain coefficients can be complex numbers or records with `r` and `i` fields.

The output is CSV on standard output with the columns `frequency_centre`, `real`, `imag`, `gain_magnitude` and `relative_db`. With `G = abs(gain_coeff) * 2**gain_exp`, the last column is `10 log10(abs(vis) / G²)`. It is NaN where the visibility or the gain is zero or not finite. The gain comes from the same time index as the spectrum. `--gain-time N` takes it from time index N instead.

## Read the receiver's power files

The 2018 receiver program wrote ten files per run, named `<name>.0000` to `<name>.0009`. Each file is one record of 1,024 signed 32-bit integers (4,096 bytes) with no header. Each integer belongs to one data byte position of a frame. It is a sum of squares that the receiver accumulated over the frames of 392 datagrams. The byte order is that of the computer that ran the receiver. An x86 PC is little-endian, so use `--endian little`.

The program is in [acquisition](acquisition/), with a note on what it computes and its known faults. The sums are not calibrated power.

One file is one integration:

```sh
python outrigger.py power run.0000 --endian little
```

Join the ten files of a run in name order to get a file of ten integrations:

```sh
cat run.000? > ../run.bin
python outrigger.py power ../run.bin --endian little
```

The output is CSV with the columns `integration`, `bin` and `counts`. The bin is the data byte position, counted from zero. The counts are the integers as saved.

## Read frame headers

```sh
python outrigger.py headers frames.bin
python inspect_vdif.py frames.bin
python inspect_vdif.py recording.vdif --frame 12
```

`outrigger.py headers` takes a file of 1,056-byte records. Each record is a 32-byte header followed by 1,024 data bytes. For each record it prints bytes 4 through 7 as an unsigned little-endian number. In a VDIF header that is word 1, which holds the reference epoch and the frame number within the second.

`inspect_vdif.py` decodes one VDIF frame header and prints it as JSON: byte offset, frame, header and data sizes, station, thread, time fields, channels, bits and samples per frame. `--frame 12` selects the thirteenth frame in the file. It uses only the Python standard library. [VDIF.md](VDIF.md) lists the fields and says how to check that the 1,056-byte records are VDIF frames.

`power` and `headers` stop with an error on an empty file and on a file that ends with an incomplete record.

## Plot inputs and changes over time

`plot_outrigger.py` saves a PNG file and opens no window. It does not overwrite an existing file, so give each plot a new output path.

```sh
python -m pip install -r requirements-plots.txt
python plot_outrigger.py spectrum example.h5 ../inputs.png --inputs 0 1 --bin 300 --start 8 --count 64
python plot_outrigger.py power run.0000 ../run-0000.png --endian little --bin 300 --count 1
python plot_outrigger.py power ../run.bin ../run.png --endian little --bin 300 --count 10
python -m unittest -v test_plot_outrigger
```

The top panel follows the bin given by `--bin`, counted from zero, through the integrations. Below it is one waterfall per input with all bins and the earliest integration at the bottom. The vertical axis counts integrations.

- `spectrum` plots one to four inputs in relative dB on one color scale. It reads the file like `outrigger.py spectrum` and takes the same `--gain-time` and `--packed` options. Gray cells and gaps in the line mark values that are not finite. The title gives the frequency of the bin in the units of the file.
- `power` plots the integers as saved. One receiver file holds one integration, so it takes `--count 1`. The joined file of a run takes up to `--count 10`.

`--start` is the first integration and defaults to zero. `--count` is the number of integrations, from 1 to 256. All of them must be in the file. A spectrum plot holds at most two million values, counted as inputs times integrations times bins.

## Scope

This repository holds the reading tools and, in [acquisition](acquisition/), the 2018 receiver program as a record of how the power files were made. That program is not maintained. Recordings, hardware settings and the notebooks these tools were written from are not here. Send questions to rail@wvu.edu.
