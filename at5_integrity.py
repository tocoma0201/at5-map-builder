"""非制限Atlas v12ラスタ地図の整合性フィールドを計算する。

sat2at5 v1.5.0の人工地図と公開実装で書式を確認した。
コードや乱数状態テーブルの直接転記は行っていない。
非制限形式だけを対象とする。由来と制約はAT5_NATIVE.mdを参照。
"""
from collections import deque
import struct


def crc16(data):
    """CRC-16/ARC（反転ビット順、多項式0x8005、初期値0）。"""
    value = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ (0xA001 if value & 1 else 0)
    return value


class _Sequence:
    """31ワードの加算型漸化式。シード1から初期状態を計算する。"""
    def __init__(self):
        # 4.4BSDの線形合同法で初期化し、加算型生成器の初期系列を進める。
        series = [1]
        for _ in range(30):
            series.append((1103515245 * series[-1] + 12345) & 0xffffffff)
        # 次の書き込み位置（3）を先頭に、直前31個の値を時系列順に保持する。
        self.history = deque(series[3:] + series[:3], maxlen=31)
        for _ in range(310):
            self.next()

    def next(self):
        word = (self.history[0] + self.history[-3]) % (1 << 32)
        self.history.append(word)
        # 符号付き算術右シフトの結果を符号なし32ビット値として返す。
        return ((word if word < (1 << 31) else word - (1 << 32)) >> 1) & 0xffffffff

    def reseed(self, seed):
        words = [self.next() ^ seed]
        for _ in range(30):
            words.append((words[-1] * 0x41c64e09 + 12345) & 0xffffffff)
        self.history = deque(words[3:] + words[:3], maxlen=31)
        for _ in range(310):
            self.next()


def usage_words(stream, atlas, region_offset, region_length, file_size):
    """自作地図の非制限形式に必要な整合性マーカーだけを生成する。"""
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
