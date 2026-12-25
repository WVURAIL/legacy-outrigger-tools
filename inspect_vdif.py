"""Inspect one common VDIF header in a fixed-length, frame-aligned recording."""

import argparse
import json
import struct


def _samples(data_bytes, channels, bits, complex_data):
    # Specification 1.1.1, section 9. A complete sample holds every channel at one
    # time. Several fit in one 32-bit word, or one takes a whole number of words.
    # Several channels are defined only for bit counts that are powers of 2.
    if channels > 1 and bits & (bits - 1):
        return None
    size = channels * bits * (2 if complex_data else 1)
    words = data_bytes // 4
    if size <= 32:
        return words * (32 // size)
    return words // -(-size // 32)


def _station(number):
    # Specification 1.1.1, note 8: two ASCII characters unless the first is below "0".
    first, second = number >> 8, number & 0xFF
    if 48 <= first <= 126 and 32 <= second <= 126:
        return chr(first) + chr(second)
    return number


def _read_header(stream):
    # VDIF specification 1.1.1, words 0 through 3 (also the entire legacy header).
    raw = stream.read(16)
    if len(raw) != 16:
        raise ValueError("Missing or incomplete VDIF header")
    clock, counter, layout, source = struct.unpack("<4I", raw)
    legacy = bool(clock & (1 << 30))
    header_bytes = 16 if legacy else 32
    frame_bytes = 8 * (layout & 0xFFFFFF)
    if frame_bytes <= header_bytes:
        raise ValueError("VDIF frame length leaves no payload")
    # The specification does not forbid these values. Report them and keep reading.
    warnings = []
    if layout >> 29 > 1:
        warnings.append(f"VDIF version {layout >> 29} is above 1. "
                        "Fields are read as in specification 1.1.1")
    if counter >> 30:
        warnings.append("Unassigned bits of word 1 are not zero")
    edv = None
    if not legacy:
        extra = stream.read(16)
        if len(extra) != 16:
            raise ValueError("Incomplete VDIF extension")
        edv = extra[3]
    channels = 1 << ((layout >> 24) & 31)
    bits = 1 + ((source >> 26) & 31)
    complex_data = bool(source >> 31)
    return {
        "frame_bytes": frame_bytes,
        "header_bytes": header_bytes,
        "data_bytes": frame_bytes - header_bytes,
        "version": layout >> 29,
        "extended_data_version": edv,
        "invalid_data": bool(clock >> 31),
        "reference_epoch": (counter >> 24) & 63,
        "seconds_from_epoch": clock & 0x3FFFFFFF,
        "frame_in_second": counter & 0xFFFFFF,
        "station_id": source & 0xFFFF,
        "station": _station(source & 0xFFFF),
        "thread_id": (source >> 16) & 1023,
        "channels": channels,
        "bits_per_component": bits,
        "complex_data": complex_data,
        "samples_per_frame": _samples(frame_bytes - header_bytes, channels, bits, complex_data),
        "warnings": warnings,
    }


def inspect_frame(filename, frame=0):
    """Seek by physical frame index. Only the first and selected headers are read."""
    with open(filename, "rb") as stream:
        first = _read_header(stream)
        size = first["frame_bytes"]
        count, tail = divmod(stream.seek(0, 2), size)
        if tail:
            raise ValueError("File length is not a multiple of the first frame size")
        if not 0 <= frame < count:
            raise ValueError(f"Frame index must be between 0 and {count - 1}")
        selected = first
        if frame:
            stream.seek(frame * size)
            selected = _read_header(stream)
            if any(selected[k] != first[k] for k in ("frame_bytes", "header_bytes", "version")):
                raise ValueError("Selected frame layout differs from the first frame")
    return {"frame_index": frame, "byte_offset": frame * size, "frame_count": count, **selected}


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording")
    parser.add_argument("--frame", type=int, default=0, help="zero-based physical frame index")
    options = parser.parse_args(args)
    try:
        result = inspect_frame(options.recording, options.frame)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
