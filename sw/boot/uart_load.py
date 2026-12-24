#!/usr/bin/env python3
"""Loads a program into the chip over its UART and starts it.

The frame format is described in boot.S. Needs pyserial to talk to a real port.
"""

import argparse
import struct
import sys
import zlib
from pathlib import Path

SYNC = 0xA5
CHUNK = 1024  # bytes per frame: what a resend costs


def segments(path):
    """(load address, contents) of each part of an ELF. A .bin is one part at 0."""
    elf = Path(path).read_bytes()
    if Path(path).suffix == ".bin":
        return [(0, elf)]
    if elf[:6] != b"\x7fELF\x01\x01":
        raise ValueError(f"{path}: not a 32-bit little-endian ELF")
    phoff = struct.unpack_from("<I", elf, 28)[0]
    phentsize, phnum = struct.unpack_from("<HH", elf, 42)
    out = []
    for i in range(phnum):
        kind, offset, _, paddr, filesz = struct.unpack_from("<5I", elf, phoff + i * phentsize)
        if kind == 1 and filesz:  # PT_LOAD
            out.append((paddr, elf[offset : offset + filesz]))
    return out


def frame(addr, payload=b""):
    body = struct.pack("<II", addr, len(payload)) + payload
    return bytes([SYNC]) + body + struct.pack("<I", zlib.crc32(body))


def frames(path):
    """All frames that load a program and start it."""
    for addr, data in segments(path):
        for i in range(0, len(data), CHUNK):
            yield frame(addr + i, data[i : i + CHUNK])
    yield frame(0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("program", help="ELF, or flat .bin for address 0")
    ap.add_argument("port", help="e.g. /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    args = ap.parse_args()

    import serial

    todo = list(frames(args.program))
    with serial.Serial(args.port, args.baud, timeout=5) as port:
        port.reset_input_buffer()
        for n, data in enumerate(todo, 1):
            for _ in range(3):
                port.write(data)
                reply = port.read(1)
                if reply == b"R":  # reset while the port was being opened
                    reply = port.read(1)
                if reply == b"K":
                    break
            else:
                sys.exit(f"frame {n}/{len(todo)}: last reply {reply!r}, giving up")
            print(f"\r{n}/{len(todo)}", end="", file=sys.stderr)
        print(file=sys.stderr)
        while True:  # show what the program prints
            sys.stdout.buffer.write(port.read(port.in_waiting or 1))
            sys.stdout.flush()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
