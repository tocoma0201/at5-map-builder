"""ラスタAT5 v12の読み取り専用索引解析・BC1復号。

SeaBathy AT5 Chart Maker v1.5.0の技術資料、公開実装
（docs/TECHNICAL.md、src/at5.cpp）、人工地図の実測で書式を確認。
内製検証は実測済みの非制限v12ラスタ形式のみ対応する。
外部検証も利用できる。制限付き地図は対象外。由来はAT5_NATIVE.md参照。
"""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
from at5_raster import RADIUS, TILE, PAYLOAD, decode_bc1, projected, world_pixel_to_projected


class Unsupported(ValueError):
    pass


def verifier_path(value=None):
    path = value or os.environ.get("SEABATHY_EXE") or shutil.which("sat2at5")
    if not path or not Path(path).is_file():
        raise Unsupported("AT5 verifier required: --decoder-exe / SEABATHY_EXE (sat2at5 v1.5.0)")
    return Path(path).resolve()


def certify(path, exe):
    # v1.5.0ではヘッダーだけの検査でも正常終了し得る。
    # 終了コードに加え、非制限形式とラスタ本体の検証結果を必須とする。
    result = subprocess.run([str(exe), "verify", str(path), "-v"],
                            cwd=exe.parent, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=600)
    output = result.stdout + result.stderr
    if result.returncode or "=> INVALID" in output:
        raise ValueError(f"External AT5 verification failed: {path.name}\n{output[-1500:]}")
    if not re.search(r"key usage:\s*UnrestrictedUse\b", output):
        raise Unsupported(f"Not confirmed unrestricted: {path.name}")
    match = re.search(r"3D texture level\s+\S+\s+\([^)]+\),\s+\d+ blocks,\s+(\d+) tiles", output)
    if not match or "=> VALID" not in output:
        raise Unsupported(f"Raster body not verified: {path.name}")
    return int(match[1])


class Reader:
    def __init__(self, stream, limit):
        self.stream, self.limit = stream, limit

    def tell(self):
        return self.stream.tell()

    def seek(self, offset):
        if not 0 <= offset <= self.limit:
            raise ValueError("AT5 offset outside section")
        self.stream.seek(offset)

    def raw(self, count):
        if count < 0 or self.tell() + count > self.limit:
            raise ValueError("Truncated AT5 section")
        data = self.stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated AT5 file")
        return data

    def unpack(self, fmt):
        return struct.unpack("<" + fmt, self.raw(struct.calcsize("<" + fmt)))

    def integer(self):
        first = self.raw(1)[0]
        width, shift = (1, 1) if first & 1 else (2, 2) if first & 2 else (3, 3) if first & 4 else (4, 3)
        return int.from_bytes(bytes([first]) + self.raw(width-1), "little") >> shift

    def string(self):
        n = self.raw(1)[0]
        if n == 255:
            n, = self.unpack("H")
        return self.raw(n).decode("utf-8", "replace")

    def skip(self, n):
        self.seek(self.tell() + n)


@dataclass(frozen=True)
class Tile:
    path: Path
    offset: int

    def image(self):
        with self.path.open("rb") as f:
            f.seek(self.offset)
            payload = f.read(PAYLOAD)
        if len(payload) != PAYLOAD:
            raise ValueError("Truncated BC1 tile")
        # AT5の南端始まりの画像を、北が上のRGBAに戻す。
        return decode_bc1(payload)


def raster_description(name, description, filename, level):
    """実測済みの内製・SeaBathy・IMCの命名規則を照合する。"""
    # IMCは内部名をコピー時に書き換えない。先頭文字なしで生成される場合もある。
    # Work Directory名の挿入と分割番号は、実際の解像度で照合する。
    suffix = str(level) + r"(?:_(\d+))?\.at5"
    raw = (re.fullmatch(r"_3DTexture_" + suffix, name)
           or re.fullmatch(r"_3DTexture_(?=[^/\\]*[^0-9_/\\])[^/\\]+_" + suffix, name))
    if raw and (description == "" or re.fullmatch(r"M=[A-Za-z0-9-]{1,32}", description)):
        if name == filename:
            return description
        copied = re.fullmatch(r"([A-Za-z0-9-]{1,32})?_3DTexture_"
                              + str(level) + r"(?:_(\d+))?\.at5", filename)
        if copied and (raw[1] is None) == (copied[2] is None):
            same_index = raw[1] is None or int(raw[1]) == int(copied[2])
            prefix = copied[1] or ""
            if same_index and (not description or description == "M=" + prefix):
                # 内部の地図名が空でも別の先頭文字の地図と混ぜない。
                return description or ("M=" + prefix if prefix else "")
    if description.startswith("M="):
        from at5_output import prefixed_raster_name
        try:
            normalized = prefixed_raster_name(name, description[2:])
        except ValueError:
            normalized = None
        if name == filename or normalized == filename:
            return description
    raise ValueError(f"Atlas filename/description mismatch: {filename}")


def read_index(path, exe):
    path = Path(path).resolve()
    native = exe == "native"
    count = None if native else certify(path, exe)
    size = path.stat().st_size
    with path.open("rb") as f:
        r = Reader(f, size)
        magic, kind, version, minor, start, length, inverse, atlas_size = r.unpack("2sHHHIIII")
        if magic != b"\x55\xaa" or kind != 5 or version != 12 or minor != 0:
            raise Unsupported(f"Unsupported atlas header: {path.name}")
        if start != 0 or length != size-44 or inverse != (~size & 0xffffffff):
            raise ValueError("Invalid AT5 length fields")
        base = 44 + atlas_size
        if not 44 < base < size or atlas_size > 1024*1024:
            raise ValueError("Invalid atlas header size")
        r.limit = base
        r.seek(44)
        name, date, description = (r.string() for _ in range(3))
        fields = r.unpack("13I")
        if native:
            from at5_integrity import crc16, header_checksum, usage_words
            if base-r.tell()!=22*4:
                raise Unsupported("Unsupported atlas raster metadata")
            fields=fields+r.unpack("22I")
            if (fields[12]+195 != size-base or fields[31]!=fields[12]+189
                    or fields[32]!=1 or fields[33]!=fields[12]+190 or fields[34]!=5):
                raise Unsupported("Unsupported raster footer")
            r.seek(0)
            header=r.raw(44)
            atlas=r.raw(atlas_size)
            if header_checksum(header)!=struct.unpack_from("<H",header,24)[0]:
                raise ValueError("AT5 header checksum mismatch")
            if crc16(atlas)!=struct.unpack_from("<H",header,26)[0]:
                raise ValueError("AT5 atlas CRC mismatch")
            if usage_words(f,atlas,base+fields[31],fields[32],size)!=header[28:44]:
                raise Unsupported("AT5 unrestricted integrity marker not established")

        r.limit = size
        r.seek(base + fields[6] + 9)
        typ = r.string()
        match = re.fullmatch(r"CoastTexture(\d+)", typ)
        if not match:
            raise Unsupported(f"Unsupported texture type: {typ}")
        level = int(match[1])
        if not 1 <= level <= 8192 or level & (level-1):
            raise Unsupported(f"Unsupported resolution: {level}")
        if native:
            description = raster_description(name, description, path.name, level)
        cell_size = level * TILE
        index = base + fields[10] - 1
        end = base + fields[12]
        if not base <= index < end <= size:
            raise ValueError("Invalid block section")
        r.seek(index)
        r.limit = end
        n = r.integer()
        if not 1 <= n <= (end-index)//2:
            raise ValueError("Invalid block count")
        offsets = []
        for _ in range(n):
            offsets.append(r.integer())
            r.integer()
        data = r.tell()
        if native and (data-index != fields[11] or not 0 < fields[8] < fields[10]):
            raise ValueError("Invalid AT5 section length")
        if offsets != sorted(set(offsets)) or offsets[0] != 0 or data+offsets[-1] >= end:
            raise ValueError("Invalid block index")
        tiles = {}
        for i, offset in enumerate(offsets):
            r.limit = data+offsets[i+1] if i+1 < n else end
            r.seek(data+offset)
            if native:
                signature,bx,bkind,bversion,*bbox_and_flags=r.unpack("4B4iH")
                if (signature,bkind,bversion)!=(16,2,1):
                    raise Unsupported("Unsupported raster block type")
            else:
                r.skip(22)
            r.string()
            records = r.integer()
            if records > 64:
                raise Unsupported("Unsupported block records")
            r.skip(records*8)
            r.integer()
            node_len=r.integer()
            r.skip(r.integer()*8)
            for _ in range(records):
                r.skip(16)
                r.skip(r.integer()*3)
            node_start=r.tell()
            ox, oy, sx, sy, nx, ny = r.unpack("iiiiHH")
            if sx != cell_size or sy != cell_size or ox % sx or oy % sy or not (1 <= nx <= 256 and 1 <= ny <= 256):
                raise Unsupported("Unsupported tile grid")
            if r.integer() != nx*ny:
                raise ValueError("Invalid tile grid count")
            cells = [(r.integer(), r.integer()) for _ in range(nx*ny)]
            data_start = r.tell()
            if native and data_start-node_start!=node_len:
                raise ValueError("Invalid tile node length")
            spans = []
            for j, (off, length_field) in enumerate(cells):
                if not length_field:
                    continue
                r.seek(data_start+off)
                if r.integer() != 1:
                    raise Unsupported("Unsupported raster cell encoding")
                r.integer()
                r.integer()
                if r.integer() != PAYLOAD+4 or r.unpack("I")[0] != PAYLOAD:
                    raise ValueError("Invalid BC1 data length")
                payload = r.tell()
                if native and length_field!=payload-(data_start+off)-4:
                    raise ValueError("Invalid raster cell index length")
                r.skip(PAYLOAD)
                spans.append((data_start+off, r.tell()))
                key = (ox//sx+j%nx, oy//sy+j//nx)
                if key in tiles:
                    raise ValueError("Duplicate raster tile")
                tiles[key] = Tile(path, payload)
            spans.sort()
            if native:
                if not spans or spans[0][0]!=data_start or spans[-1][1]!=r.limit or any(a[1]!=b[0] for a,b in zip(spans,spans[1:])):
                    raise ValueError("Incomplete or overlapping AT5 cell spans")
                block_keys=[(ox//sx+j%nx,oy//sy+j//nx) for j,(_,length_field) in enumerate(cells) if length_field]
                xs,ys=zip(*block_keys)
                if tuple(bbox_and_flags[:4])!=(min(xs)*sx,min(ys)*sy,(max(xs)+1)*sx,(max(ys)+1)*sy):
                    raise ValueError("Invalid raster block bounds")
            if any(b[0] < a[1] for a,b in zip(spans, spans[1:])):
                raise ValueError("Overlapping tile payloads")
        if native and tiles:
            xs,ys=zip(*tiles)
            bounds=struct.unpack("<4i",struct.pack("<4I",*fields[:4]))
            if bounds!=(min(xs)*cell_size,min(ys)*cell_size,(max(xs)+1)*cell_size,(max(ys)+1)*cell_size):
                raise ValueError("Invalid atlas raster bounds")
        if not tiles or (count is not None and len(tiles) != count):
            raise ValueError("Tile count does not agree with external verifier")
    return level, description, tiles


def open_chart(paths, exe):
    levels = {}
    descriptions = set()
    for path in paths:
        level, description, tiles = read_index(path, exe)
        descriptions.add(description)
        group = levels.setdefault(level, {})
        if group.keys() & tiles.keys():
            raise ValueError(f"Duplicate tiles across AT5 files: {level} m/px")
        group.update(tiles)
    if not levels or len(descriptions) != 1:
        raise ValueError("Select AT5 files belonging to one chart")
    return levels


def files_for(path):
    p = Path(path).resolve()
    paths = sorted(v for v in p.rglob("*") if v.is_file() and v.suffix.lower() == ".at5") if p.is_dir() else [p]
    if not paths or any(not p.is_file() or p.suffix.lower() != ".at5" for p in paths):
        raise ValueError("No AT5 files")
    return paths


