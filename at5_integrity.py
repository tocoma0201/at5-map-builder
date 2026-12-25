"""Integrity fields for independently generated, unrestricted Atlas v12 raster charts.

Protocol facts checked against synthetic output from sat2at5 v1.5.0 and its
published implementation. No third-party code or random-state table copied.
This module supports ONLY the public/unrestricted chart profile.
"""
from collections import deque
import struct


def crc16(data):
    """Reflected CRC-16/ARC, polynomial 0x8005, initial value zero."""
    value = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ (0xA001 if value & 1 else 0)
    return value


class _Sequence:
    """31-word additive recurrence, initialized algorithmically (seed 1)."""
    def __init__(self):
        # 4.4BSD linear congruential initial state, then warm up the BSD additive generator.
        series = [1]
        for _ in range(30):
            series.append((1103515245 * series[-1] + 12345) & 0xffffffff)
        # deque starts at the next write position (3), with previous
        # 31 sequence values in chronological order.
        self.history = deque(series[3:] + series[:3], maxlen=31)
        for _ in range(310):
            self.next()

    def next(self):
        word = (self.history[0] + self.history[-3]) % (1 << 32)
        self.history.append(word)
        # Signed arithmetic shift, returned as its unsigned representation.
        return ((word if word < (1 << 31) else word - (1 << 32)) >> 1) & 0xffffffff

    def reseed(self, seed):
        words = [self.next() ^ seed]
        for _ in range(30):
            words.append((words[-1] * 0x41c64e09 + 12345) & 0xffffffff)
        self.history = deque(words[3:] + words[:3], maxlen=31)
        for _ in range(310):
            self.next()


def usage_words(stream, atlas, region_offset, region_length, file_size):
    """Generate only the unrestricted-use integrity marker of an own chart."""
    if region_length != 1 or not 44+len(atlas) <= region_offset <= file_size-region_length:
        raise ValueError("Unsupported public raster integrity region")
    size = file_size-44
    def byte_at(offset):
        if not 0 <= offset < file_size:
            raise ValueError("Invalid integrity byte offset")
        stream.seek(offset)
        b = stream.read(1)
        if len(b) != 1:
            raise ValueError("Truncated integrity byte")
        return b
    stream.seek(region_offset)
    region=stream.read(region_length)
    accumulator = bytearray(b"UnrestrictedUse"+struct.pack("<H",crc16(atlas))+byte_at(file_size-1)+region)
    sequence = _Sequence()
    marker = bytearray()
    for _ in range(4):
        checksum=crc16(accumulator)
        sequence.reseed(checksum)
        word = 0
        for _ in range(1+(checksum & 15)):
            word=sequence.next()
        field=struct.pack("<I",word)
        marker.extend(field)
        accumulator.extend(field)
        for _ in range(16):
            accumulator.extend(byte_at(44+sequence.next()%size))
    return bytes(marker)


def header_checksum(header):
    if len(header)!=44:
        raise ValueError("Invalid header length")
    return (~(sum(header[:24])+sum(header[26:]))) & 0xffff
