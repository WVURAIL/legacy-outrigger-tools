# Inspect a saved VDIF frame

`inspect_vdif.py` decodes one frame header of a VLBI Data Interchange Format
(VDIF) file. The file must hold whole frames of one length, starting at its
first byte. The tool opens the file for reading only and uses only the Python
standard library.

```sh
python inspect_vdif.py recording.vdif
python inspect_vdif.py recording.vdif --frame 12
python -m unittest -v test_inspect_vdif
```

The first command reads frame zero. The second reads the thirteenth frame in
the file, counting the frames of all threads in file order. Both print JSON.

## Fields

- `frame_index`, `byte_offset`, `frame_count`: the selected frame, the byte
  where it starts and the number of frames in the file.
- `frame_bytes`: the frame length with its header. The header stores it in
  units of 8 bytes and the tool multiplies by 8.
- `header_bytes`: 32 for a standard header, 16 for a legacy header.
- `data_bytes`: `frame_bytes` minus `header_bytes`.
- `version`: the VDIF version number.
- `extended_data_version`: byte 3 of word 4, or `null` for a legacy header.
- `invalid_data`: true when the recorder marked the data of this frame invalid.
- `reference_epoch`, `seconds_from_epoch`, `frame_in_second`: the time fields
  as stored. The tool does not convert them to a date.
- `station_id`: the station field as a number.
- `station`: the same field as two characters, for example `"GB"` for 18242,
  when both bytes are printable ASCII and the first is `0` or above.
  Otherwise it repeats the number.
- `thread_id`: frames of different threads can share a `frame_in_second`, so
  compare both between frames.
- `channels`, `bits_per_component`, `complex_data`: the data layout. The bits
  are those of one real sample or of one part of a complex sample.
- `samples_per_frame`: the number of sample times that fit in `data_bytes`,
  each with all channels, packed by the rules of section 9 of the
  specification. It is `null` for several channels with a bit count that is
  not a power of 2, because section 9 does not define that layout.
- `warnings`: a list of text lines. The tool adds one when the two unassigned
  bits of word 1 are not zero and one when the version number is above 1.
  It reads the rest of the header in both cases.

## The 1,056-byte records

`outrigger.py headers` reads records of 1,056 bytes: a 32-byte header and
1,024 data bytes. That is the frame size the 2018 receiver program assumed
for the frames in each datagram. A standard VDIF header is also 32 bytes.
This repository holds no recording, so it does not show that the header of
those records is a VDIF header. To check a file of such records, run:

```sh
python inspect_vdif.py frames.bin
```

The VDIF frame length field counts units of 8 bytes. A VDIF frame of 1,056
bytes with a standard header holds 132 in that field, and the report shows
`"frame_bytes": 1056`, `"header_bytes": 32` and `"data_bytes": 1024`. Any
other frame size, or an error about the file length, means the file is not
made of such frames.
Repeat the check on other frames with `--frame`. The tool stops with an
error when the selected frame gives a different frame size, header size or
version than the first frame.

The receiver read every data byte as one complex sample with two 4-bit
parts. A header that agrees with it shows `"bits_per_component": 4` and
`"complex_data": true`, and `channels` times `samples_per_frame` is 1,024.

## Limits

The first header sets the frame size. The tool checks that the file length
is a whole number of frames and reads only the first header and the selected
one. It does not read the data bytes and does not check that frames follow
each other in time. It decodes words 0 to 3 with the layout of VDIF
specification 1.1.1. These words are the whole legacy header and the first
half of the standard header. It does not decode words 4 to 7 beyond the
extended data version.

The header layout is on pages 5 to 7 of the
[VDIF specification 1.1.1](https://vlbi.org/wp-content/uploads/2019/03/VDIF_specification_Release_1.1.1.pdf).
[Baseband](https://baseband.readthedocs.io/en/stable/vdif/index.html) reads
the samples of a VDIF file.
