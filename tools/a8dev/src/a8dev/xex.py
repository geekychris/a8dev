"""Atari DOS binary load files (.xex): parse and write, byte for byte.

A file is a list of segments, each ``[FF FF] start end data`` (the ``FF FF`` header is required on the
first segment and allowed on any other). ``write(parse(d)) == d`` for every well-formed file, which is
what the disassembler's round trip relies on. Two addresses are special to the loader:

* RUNAD  ``$02E0``: where to jump when loading is done (a segment that loads these two bytes);
* INITAD ``$02E2``: called after the segment *before* it has loaded (once per such segment).

Those segments are kept in the list like any other (they are part of the file) but ``Xex.loadable()``
leaves them out of the memory picture.
"""
from __future__ import annotations

from dataclasses import dataclass, field

RUNAD = 0x02E0
INITAD = 0x02E2


class XexError(ValueError):
    pass


@dataclass
class Segment:
    start: int
    data: bytes
    header: bool = False          # an FF FF marker precedes this segment

    @property
    def end(self) -> int:         # inclusive, as in the file
        return self.start + len(self.data) - 1

    @property
    def special(self) -> str | None:
        if self.start in (RUNAD, INITAD) and len(self.data) == 2:
            return "runad" if self.start == RUNAD else "initad"
        return None

    def to_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "size": len(self.data), "special": self.special}


@dataclass
class Xex:
    segments: list[Segment] = field(default_factory=list)

    def loadable(self) -> list[Segment]:
        return [s for s in self.segments if s.special is None]

    @property
    def runad(self) -> int | None:
        for s in reversed(self.segments):
            if s.special == "runad":
                return s.data[0] | s.data[1] << 8
        return None

    @property
    def initads(self) -> list[int]:
        return [s.data[0] | s.data[1] << 8 for s in self.segments if s.special == "initad"]


def parse(data: bytes) -> Xex:
    n = len(data)
    if n < 6 or data[0] != 0xFF or data[1] != 0xFF:
        raise XexError("not an Atari binary file (no FF FF header)")
    pos = 0
    segs: list[Segment] = []
    while pos < n:
        header = False
        if pos + 2 <= n and data[pos] == 0xFF and data[pos + 1] == 0xFF:
            header = True
            pos += 2
            if pos >= n:
                break                                  # a trailing marker with nothing after it
        if pos + 4 > n:
            raise XexError(f"truncated segment header at offset {pos}")
        start = data[pos] | data[pos + 1] << 8
        end = data[pos + 2] | data[pos + 3] << 8
        pos += 4
        if end < start:
            raise XexError(f"segment end ${end:04X} before start ${start:04X} at offset {pos - 4}")
        size = end - start + 1
        if pos + size > n:
            raise XexError(f"segment ${start:04X}-${end:04X} is cut off ({n - pos} of {size} bytes)")
        segs.append(Segment(start, bytes(data[pos:pos + size]), header))
        pos += size
    if not segs:
        raise XexError("no segments")
    segs[0].header = True
    return Xex(segs)


def write(xex: Xex | list[Segment]) -> bytes:
    segs = xex.segments if isinstance(xex, Xex) else xex
    out = bytearray()
    for i, s in enumerate(segs):
        if not s.data:
            raise XexError("empty segment")
        if i == 0 or s.header:
            out += b"\xff\xff"
        out += bytes([s.start & 0xFF, s.start >> 8, s.end & 0xFF, s.end >> 8]) + s.data
    return bytes(out)


def make(segments: list[tuple[int, bytes]], runad: int | None = None) -> bytes:
    """Build a file from (start, data) pairs, plus an optional RUNAD segment."""
    segs = [Segment(a, bytes(d), i == 0) for i, (a, d) in enumerate(segments)]
    if runad is not None:
        segs.append(Segment(RUNAD, bytes([runad & 0xFF, runad >> 8])))
    return write(segs)
