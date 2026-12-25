# Inspect a saved VDIF frame

Use this read-only example on an aligned, fixed-length VLBI Data Interchange
Format (VDIF) file. It uses the Python standard library. Confirm the recorder
format first. The 1,056-byte records handled by `outrigger.py headers` have
no established VDIF identification.

```sh
python inspect_vdif.py recording.vdif
python inspect_vdif.py recording.vdif --frame 12
python -m unittest -v test_inspect_vdif
```

The first command reads frame zero. The second seeks to the thirteenth
physical frame, counting all threads in file order. Both print JSON.
Compare `thread_id` and `frame_in_second` across frames. Two threads can
share a frame number. A true `invalid_data` flag means the recorder marked
that payload invalid.

The report includes the raw numeric station ID, channel count, bits per
real or complex component, frame length and byte offset. It preserves
the encoded reference epoch, seconds and frame counter. To derive an
absolute timestamp, establish the recording era and frame rate independently.

## Limits

The first header sets the frame size. The tool checks file length and
reads only the first and selected headers. It assumes one layout throughout,
without an outer packet wrapper, leading bytes or gaps in frame alignment.
It cannot establish continuity, validate the payload or detect every corrupt
header. A successful parse alone cannot identify a file as VDIF.

The reader supports the common fields of header versions 0 and 1 with
16-byte legacy or 32-byte standard headers. It reports the extended data
version for standard headers and leaves extension contents uninterpreted.
See the [VDIF 1.1.1 header layout, pages 5–7](https://vlbi.org/wp-content/uploads/2019/03/VDIF_specification_Release_1.1.1.pdf)
and the [Baseband VDIF guide](https://baseband.readthedocs.io/en/stable/vdif/index.html)
for working with full sample streams.
