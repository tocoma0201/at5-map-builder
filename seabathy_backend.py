"""外部SeaBathy sat2at5を利用する試験版バックエンド。GPLコードは同梱しない。"""
from contextlib import closing
import io
import re
import sqlite3
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image
from map_raster_source import TILE_SIZE, inverse_world_pixel
from at5_output import copy_outputs, validate_chart_name, prefixed_raster_name


def make_mbtiles(path, source_folder, metadata, name):
    """生成したXYZ PNGを再サンプリングせず、TMSの行順に格納する。"""
    if metadata.get("complete") is not True:
        raise ValueError("PNG generation is incomplete")
    z = metadata["zoom"]
    n = 1 << z
    x1, y1 = metadata["tile_range"]["start"]
    x2, y2 = metadata["tile_range"]["end"]
    if not (0 <= x1 <= x2 < n and 0 <= y1 <= y2 < n):
        raise ValueError("Invalid XYZ range")
    west, north = inverse_world_pixel(x1 * TILE_SIZE, y1 * TILE_SIZE, z)
    east, south = inverse_world_pixel((x2 + 1) * TILE_SIZE, (y2 + 1) * TILE_SIZE, z)
    credit = "; ".join(filter(None, (metadata.get("attribution"),
                                     metadata.get("overlay_attribution"))))
    with NamedTemporaryFile(dir=path.parent, suffix=".mbtiles", delete=False) as f:
        temp = Path(f.name)
    try:
        with closing(sqlite3.connect(temp)) as db, db:
            db.executescript("""
                CREATE TABLE metadata (name TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER,
                    tile_row INTEGER, tile_data BLOB,
                    PRIMARY KEY (zoom_level, tile_column, tile_row));
            """)
            db.executemany("INSERT INTO metadata VALUES (?,?)", {
                "name": name, "type": "baselayer", "version": "1.3",
                "format": "png", "minzoom": str(z), "maxzoom": str(z),
                "bounds": f"{west:.12f},{south:.12f},{east:.12f},{north:.12f}",
                "attribution": credit,
            }.items())
            for chunk in metadata["chunks"]:
                a, b = chunk["start"]
                c, d = chunk["end"]
                if not (x1 <= a <= c <= x2 and y1 <= b <= d <= y2):
                    raise ValueError("Chunk outside XYZ range")
                with Image.open(source_folder / chunk["png"]) as image:
                    if image.size != ((c-a+1)*TILE_SIZE, (d-b+1)*TILE_SIZE):
                        raise ValueError(f"Unexpected PNG size: {chunk['png']}")
                    for y in range(b, d+1):
                        for x in range(a, c+1):
                            left, top = (x-a)*TILE_SIZE, (y-b)*TILE_SIZE
                            tile = image.crop((left, top, left+TILE_SIZE, top+TILE_SIZE))
                            encoded = io.BytesIO()
                            tile.save(encoded, format="PNG")
                            db.execute("INSERT INTO tiles VALUES (?,?,?,?)",
                                       (z, x, n-1-y, encoded.getvalue()))
            count = db.execute("SELECT count(*) FROM tiles").fetchone()[0]
            if count != (x2-x1+1)*(y2-y1+1) or count != metadata["tile_count"]:
                raise ValueError("Incomplete MBTiles coverage")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def validate_project_name(name):
    """既存呼び出しとの互換性を保ち、共通の地図名規則を使う。"""
    return validate_chart_name(name)


def convert(exe, mbtiles, out, name, zoom, finest=1, coarsest=8192, *, runner=None):
    """公開CLIで生成・検証し、外部ファイル名だけIMC形式に揃える。"""
    validate_project_name(name)
    out.mkdir(exist_ok=False, parents=True)
    runner = runner or subprocess.run
    command = [str(exe), str(mbtiles), "-o", str(out),
               "--zoom", str(zoom), "--finest", f"{finest:g}",
               "--coarsest", f"{coarsest:g}", "--desc", name, "--project", name]
    print("+", subprocess.list2cmdline(command), flush=True)
    runner(command, cwd=exe.parent, check=True)
    files = sorted(out.glob("*.at5"))
    pattern = re.compile(r"_3DTexture_" + re.escape(name) + r"_(\d+)(?:_(\d+))?\.at5")
    levels = {}
    for file in files:
        match = pattern.fullmatch(file.name)
        if not match or file.stat().st_size == 0:
            raise RuntimeError(f"Unexpected SeaBathy output: {file.name}")
        level = int(match[1])
        if level < finest or level > coarsest or level & (level-1):
            raise RuntimeError(f"Unexpected resolution: {file.name}")
        levels.setdefault(level, []).append(None if match[2] is None else int(match[2]))
    if not files:
        raise RuntimeError("SeaBathy generated no AT5 files")
    if min(levels) != finest:
        raise RuntimeError("SeaBathy did not generate the requested finest resolution")
    for level, parts in levels.items():
        if parts != [None] and (None in parts or sorted(parts) != list(range(len(parts)))):
            raise RuntimeError(f"Invalid AT5 split sequence: {level}")
    for file in files:
        runner([str(exe), "verify", str(file)], cwd=exe.parent, check=True)
    # SeaBathy内部の地図名・整合性情報は変更しない。
    # 実機用の外部ファイル名を従来のIMCと同じ形式に揃える。
    renamed = []
    for file in files:
        target = file.with_name(prefixed_raster_name(file.name, name))
        if target.exists():
            raise FileExistsError(target)
        file.rename(target)
        renamed.append(target)
    print(f"SeaBathy: {len(files)} structurally verified AT5 files")
    return sorted(renamed)

