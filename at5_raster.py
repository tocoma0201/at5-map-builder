"""ラスタAT5の座標、解像度、画像復号と入力範囲の共通処理。"""
import math
from pathlib import Path

from PIL import Image

RADIUS = 6356752.3142
TILE = 256
PAYLOAD = 32768


def levels_for(finest, coarsest):
    """要求された解像度を細かい順に列挙する（1～8192の2の累乗）。"""
    if not (1 <= finest <= coarsest <= 8192) or finest & (finest - 1) or coarsest & (coarsest - 1):
        raise ValueError("Resolution must be powers of two within 1..8192")
    return [1 << k for k in range(finest.bit_length() - 1, coarsest.bit_length())]


def projected(lon, lat):
    """緯度経度をLowrance球面Mercatorのメートル座標に変換する。"""
    return RADIUS * math.radians(lon), RADIUS * math.asinh(math.tan(math.radians(lat)))


def world_pixel_to_projected(x, y, zoom):
    """北を上とするXYZ画素座標を、北方向が正の投影座標へ変換する。"""
    span = 2 * math.pi * RADIUS
    n = TILE * (1 << zoom)
    return (x / n - .5) * span, (.5 - y / n) * span


def grid(bbox, level):
    """指定範囲を覆うタイル座標の半開区間を返す。"""
    south, west, north, east = bbox
    if not (-85 < south < north < 85 and -180 <= west < east <= 180):
        raise ValueError("Invalid bounds / antimeridian unsupported")
    left, bottom = projected(west, south)
    right, top = projected(east, north)
    step = level * TILE
    return math.floor(left / step), math.floor(bottom / step), math.ceil(right / step), math.ceil(top / step)


def decode_bc1(payload):
    """南端から格納されたBC1を、北が上のRGBA画像へ戻す。"""
    if len(payload) != PAYLOAD:
        raise ValueError("Invalid BC1 length")
    return Image.frombytes("RGBA", (TILE, TILE), payload, "bcn", (1,)).transpose(
        Image.Transpose.FLIP_TOP_BOTTOM
    )


def source_layout(metadata, folder):
    """チャンク一覧の範囲・重複・欠落・パス逸脱を検査し、画素矩形を返す。

    画像本体の寸法・透明度は各呼び出し元の用途に応じて検査する。
    """
    folder = Path(folder).resolve()
    zoom = metadata["zoom"]
    if type(zoom) is not int or not 0 <= zoom <= 24:
        raise ValueError("Invalid XYZ zoom")
    a, b = metadata["tile_range"]["start"]
    c, d = metadata["tile_range"]["end"]
    if not all(type(v) is int for v in (a, b, c, d)):
        raise ValueError("Invalid XYZ range")
    if not (0 <= a <= c < 1 << zoom and 0 <= b <= d < 1 << zoom):
        raise ValueError("Invalid XYZ range")

    chunks = []
    area = 0
    for chunk in metadata["chunks"]:
        x, y = chunk["start"]
        ex, ey = chunk["end"]
        if not all(type(v) is int for v in (x, y, ex, ey)):
            raise ValueError("Invalid source chunk coordinates")
        if not (a <= x <= ex <= c and b <= y <= ey <= d):
            raise ValueError("Source chunk outside range")
        path = (folder / chunk["png"]).resolve()
        if not path.is_relative_to(folder):
            raise ValueError("Source path outside input folder")
        rect = (x * TILE, y * TILE, (ex + 1) * TILE, (ey + 1) * TILE)
        # 外接矩形が重ならず、全面積が一致すれば、欠落のない矩形分割となる。
        if any(rect[0] < r[2] and rect[2] > r[0] and rect[1] < r[3] and rect[3] > r[1]
               for r, _ in chunks):
            raise ValueError("Overlapping source chunks")
        chunks.append((rect, path))
        area += (ex - x + 1) * (ey - y + 1)
    if area != (c - a + 1) * (d - b + 1) or area != metadata.get("tile_count", area):
        raise ValueError("Source coverage incomplete")
    return chunks
