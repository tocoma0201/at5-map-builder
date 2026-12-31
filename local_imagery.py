"""ローカルGeoTIFFの検査・再投影。大きな原画像は一括展開しない。"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math

from PIL import Image

SOURCE = "local_imagery"
RIGHTS_ERROR = "ローカル画像の利用許諾を確認してください / Confirm local imagery rights: --confirm-imagery-rights"
ATTRIBUTION = "利用者指定のローカル航空写真 / User-supplied local imagery"
HALF = math.pi * 6378137
MAX_FILES = 10000


def dependencies():
    try:
        import rasterio
        import numpy as np
        return rasterio, np
    except ImportError as exc:
        raise RuntimeError("GeoTIFF requires Rasterio: run setup.ps1 -LocalImagery / "
                           "GeoTIFFにはRasterioが必要です") from exc


@dataclass(frozen=True)
class Raster:
    path: Path
    bounds: tuple
    crs: str
    resolution: tuple
    alpha: int
    stamp: tuple


def file_stamp(path):
    """画像とGDALが参照するマスク・オーバービューの変更を検出する。"""
    files = [path, *(Path(str(path) + suffix) for suffix in (".msk", ".ovr", ".msk.ovr"))]
    stamps = []
    for p in files:
        try:
            st = p.stat()
            stamps.append((st.st_size, st.st_mtime_ns))
        except FileNotFoundError:
            if p == path:
                raise
            stamps.append(None)
    return tuple(stamps)


def intersects(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def xyz_bounds(start, end, zoom):
    step = 2 * HALF / (1 << zoom)
    x, y = start
    ex, ey = end
    return (-HALF + x * step, HALF - (ey + 1) * step,
            -HALF + (ex + 1) * step, HALF - y * step)


def geographic(bounds):
    w, s, e, n = bounds
    lat = lambda y: math.degrees(math.atan(math.sinh(y / 6378137)))
    return [lat(s), math.degrees(w / 6378137), lat(n), math.degrees(e / 6378137)]


def projected(bbox):
    s, w, n, e = bbox
    y = lambda lat: 6378137 * math.asinh(math.tan(math.radians(lat)))
    return (math.radians(w)*6378137, y(s), math.radians(e)*6378137, y(n))



def rgb_vrt(ds, alpha):
    """RGBと明示Alphaだけを含む仮想データセット。未定義第4バンドを完全に除外。"""
    from xml.etree.ElementTree import Element, SubElement, tostring
    from rasterio.enums import MaskFlags
    root = Element("VRTDataset", rasterXSize=str(ds.width), rasterYSize=str(ds.height))
    SubElement(root, "SRS").text = ds.crs.to_wkt()
    SubElement(root, "GeoTransform").text = ", ".join(map(str, ds.transform.to_gdal()))
    def source(parent, band, scale_mask=False):
        node = SubElement(parent, "ComplexSource" if scale_mask else "SimpleSource")
        SubElement(node, "SourceFilename", relativeToVRT="0").text = str(Path(ds.name).resolve())
        SubElement(node, "SourceBand").text = str(band)
        for tag in ("SrcRect", "DstRect"):
            SubElement(node, tag, xOff="0", yOff="0", xSize=str(ds.width), ySize=str(ds.height))
        if scale_mask:
            SubElement(node, "ScaleOffset").text = "0"
            SubElement(node, "ScaleRatio").text = str(1/255)
    # 独立した有効領域マスクがAlphaと共存する場合にも両方を尊重する。
    independent_mask = (MaskFlags.per_dataset in ds.mask_flag_enums[0]
                        and MaskFlags.alpha not in ds.mask_flag_enums[0])
    for i, (band, color) in enumerate(zip(([1,1,1] if ds.count == 1 else [1,2,3])+([alpha] if alpha else []),
                                         ["Red","Green","Blue"]+(["Alpha"] if alpha else [])), 1):
        node = SubElement(root, "VRTRasterBand", dataType="Byte", band=str(i))
        SubElement(node, "ColorInterp").text = color
        if ds.nodatavals[band-1] is not None:
            SubElement(node, "NoDataValue").text = str(ds.nodatavals[band-1])
        if alpha and band == alpha and independent_mask:
            # GDALの組み込み積でAlphaと独立マスクを合成する。Pythonコード実行は不要。
            node.set("subClass", "VRTDerivedRasterBand")
            SubElement(node, "PixelFunctionType").text = "mul"
            SubElement(node, "SourceTransferType").text = "Float32"
            source(node, band)
            source(node, "mask,1", scale_mask=True)
        else:
            source(node, band)
    if not alpha and independent_mask:
        mask = SubElement(SubElement(root, "MaskBand"), "VRTRasterBand", dataType="Byte")
        source(mask, "mask,1")
    return tostring(root, encoding="utf-8")

class Imagery:
    def __init__(self, folder):
        rio, _ = dependencies()
        from rasterio.enums import ColorInterp
        from rasterio.warp import transform_bounds
        self.folder = Path(folder).expanduser().resolve()
        if not self.folder.is_dir():
            raise ValueError("航空写真フォルダーがありません / Imagery folder not found")
        # 年代の異なる画像を意図せず混ぜない。対応外SIDは明示的に拒否。
        paths = sorted((p for p in self.folder.rglob("*") if p.is_file()
                        and p.suffix.lower() in (".tif", ".tiff", ".sid")),
                       key=lambda p: (p.relative_to(self.folder).as_posix().casefold(), p.as_posix()))
        if any(p.suffix.lower() == ".sid" for p in paths):
            raise ValueError("MrSIDは未対応です。GeoTIFFのフォルダーを別に指定してください / "
                             "MrSID is not supported; select a GeoTIFF-only folder")
        if not paths or len(paths) > MAX_FILES:
            raise ValueError("GeoTIFF not found or too many files (max 10000)")
        self.rasters = []
        for p in paths:
            if not p.resolve().is_relative_to(self.folder):
                raise ValueError("Imagery symlink outside selected folder")
            # 外部TFW/PAMによる座標の上書きを防ぎ、内部CRS/transformのみ使用。
            with rio.Env(GDAL_PAM_ENABLED="NO", PROJ_NETWORK="OFF"), rio.open(p, GEOREF_SOURCES="INTERNAL") as ds:
                if ds.driver != "GTiff" or not ds.crs or ds.transform.is_identity:
                    raise ValueError(f"内部CRS/位置情報がありません / Missing internal georeferencing: {p.name}")
                gray = ds.count == 1 and ds.colorinterp[0] == ColorInterp.gray
                if not gray and (ds.count < 3 or ds.count > 4 or tuple(ds.colorinterp[:3]) != (
                        ColorInterp.red, ColorInterp.green, ColorInterp.blue)):
                    raise ValueError(f"8bit RGB/RGBA/グレースケールGeoTIFFが必要です / 8-bit RGB/RGBA/grayscale GeoTIFF required: {p.name}")
                if any(t != "uint8" for t in ds.dtypes):
                    raise ValueError(f"8-bit GeoTIFF required: {p.name}")
                b = tuple(transform_bounds(ds.crs, "EPSG:3857", *ds.bounds, densify_pts=21))
                if not all(math.isfinite(v) for v in b) or not (-HALF <= b[0] < b[2] <= HALF and
                        -HALF <= b[1] < b[3] <= HALF) or b[2]-b[0] > HALF:
                    raise ValueError(f"Unsupported polar or antimeridian bounds: {p.name}")
                alpha = next((i for i, c in enumerate(ds.colorinterp, 1)
                              if c == ColorInterp.alpha), 0)
                if alpha and any(v is not None for v in ds.nodatavals[:3]):
                    raise ValueError(f"AlphaとRGB NoDataの併用は未対応 / Combined alpha and RGB NoData not supported: {p.name}")
                self.rasters.append(Raster(p, b, str(ds.crs), tuple(ds.res), alpha,
                                           file_stamp(p)))
        self.bounds = (min(r.bounds[0] for r in self.rasters), min(r.bounds[1] for r in self.rasters),
                       max(r.bounds[2] for r in self.rasters), max(r.bounds[3] for r in self.rasters))
        if self.bounds[2] - self.bounds[0] > HALF:
            raise ValueError("Select one local region; antimeridian mosaics are unsupported")
        # キャッシュIDにパス・ファイルサイズ・更新時刻を使用。画像の内容は外部送信しない。
        entries = [(r.path.relative_to(self.folder).as_posix(), r.stamp) for r in self.rasters]
        self.signature = hashlib.sha256(json.dumps([str(self.folder), entries],
                                                  ensure_ascii=False).encode()).hexdigest()

    def describe(self):
        return {"bounds": geographic(self.bounds), "files": len(self.rasters),
                "crs": sorted({r.crs for r in self.rasters}),
                "resolutions": sorted({r.resolution for r in self.rasters}),
                "signature": self.signature}

    def render(self, bounds, size):
        """透明マスク付きの正確なMercatorグリッドを生成。後のファイルが優先。"""
        rio, np = dependencies()
        from rasterio.enums import Resampling
        from rasterio.transform import from_bounds
        from rasterio.vrt import WarpedVRT
        from rasterio.io import MemoryFile
        if not (1 <= size[0] <= 2048 and 1 <= size[1] <= 2048):
            raise ValueError("Imagery chunk exceeds 2048 pixels")
        out = Image.new("RGBA", size)
        for r in self.rasters:
            if not intersects(bounds, r.bounds):
                continue
            if file_stamp(r.path) != r.stamp:
                raise ValueError("Imagery changed during import; rescan the folder")
            with rio.Env(GDAL_PAM_ENABLED="NO", PROJ_NETWORK="OFF", GDAL_CACHEMAX=64*1024*1024), rio.open(
                    r.path, GEOREF_SOURCES="INTERNAL") as ds:
                # 明示Alphaのみ採用。Undefinedの第4バンド(NIR等)はRGBに混ぜない。
                # Alphaなしの入力にはGDALで有効範囲・NoDataのマスクを生成する。
                with MemoryFile(rgb_vrt(ds, r.alpha), ext=".vrt") as mem, mem.open() as rgb_ds, WarpedVRT(rgb_ds, crs="EPSG:3857",
                               transform=from_bounds(*bounds, *size),
                               width=size[0], height=size[1], resampling=Resampling.bilinear,
                               src_alpha=4 if r.alpha else 0, add_alpha=not bool(r.alpha),
                               warp_mem_limit=64) as vrt:
                    rgb = vrt.read([1, 2, 3])
                    alpha = vrt.read(4)
                    rgba = np.concatenate((rgb, alpha[None, :, :]), axis=0)
                    out.alpha_composite(Image.fromarray(np.moveaxis(rgba, 0, -1)))
        return out

    def preview(self):
        w, s, e, n = self.bounds
        scale = 1536 / max(e-w, n-s)
        size = (max(1, round((e-w)*scale)), max(1, round((n-s)*scale)))
        return self.render(self.bounds, size)

    def preview_tile(self, overview, z, x, y):
        """表示倍率に応じた256px XYZタイル。低倍率だけ全体の縮小画像を利用する。"""
        if not (0 <= z <= 19 and 0 <= x < 2**z and 0 <= y < 2**z):
            raise ValueError("Invalid local preview tile")
        bounds = xyz_bounds((x, y), (x, y), z)
        if not intersects(bounds, self.bounds):
            return Image.new("RGBA", (256, 256))
        w, s, e, n = self.bounds
        sx, sy = (e-w)/overview.width, (n-s)/overview.height
        tw, ts, te, tn = bounds
        step = (te-tw)/256
        # 縮小プレビューを拡大しない。原画像から表示中の領域だけ再投影する。
        if step < max(sx, sy):
            return self.render(bounds, (256, 256))
        return overview.transform(
            (256, 256), Image.Transform.AFFINE,
            (step/sx, 0, (tw-w)/sx, 0, step/sy, (n-tn)/sy),
            resample=Image.Resampling.BILINEAR, fillcolor=(0, 0, 0, 0))
