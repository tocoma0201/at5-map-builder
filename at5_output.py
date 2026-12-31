"""変換エンジンに依存しないAT5の地図名と出力ファイルの扱い。"""
import re
import shutil


def validate_chart_name(chart):
    """AT5内部名とファイル名に使用できる地図名を確認する。"""
    if not re.fullmatch(r"[A-Za-z0-9-]{1,24}", chart) or not re.search("[A-Za-z]", chart):
        raise ValueError("Chart name: 1–24 ASCII letters/digits/hyphens, at least one letter")
    return chart


def prefixed_raster_name(filename, name):
    """SeaBathyの旧名をIMCと同じ地図名先頭の形式へ正規化する。"""
    validate_chart_name(name)
    pattern = re.escape(name) + r"_3DTexture_(\d+(?:_\d+)?\.at5)"
    legacy = r"_3DTexture_" + re.escape(name) + r"_(\d+(?:_\d+)?\.at5)"
    match = re.fullmatch(pattern, filename) or re.fullmatch(legacy, filename)
    if not match:
        raise ValueError(f"Unexpected AT5 raster name: {filename}")
    return f"{name}_3DTexture_{match[1]}"


def check_chart_available(destination, name):
    """同じ地図名の既存AT5がないことを確認（ビルド開始前・コピー直前で共用）。"""
    validate_chart_name(name)
    # Windowsのファイル名比較と旧命名の地図セットも考慮する。
    prefixes = (f"{name}_3DTexture_".casefold(), f"_3DTexture_{name}_".casefold())
    if any(p.name.casefold().startswith(prefixes) and p.suffix.casefold() == ".at5"
           for p in destination.iterdir()):
        raise RuntimeError("AT5 chart name already exists. Choose a different name or manually remove the old chart.")

def copy_outputs(files, destination, name):
    """IMCと同じ名前で排他的にコピーし、失敗時は今回の出力だけを削除する。"""
    files = list(files)
    names = [prefixed_raster_name(p.name, name) for p in files]
    if len(set(n.casefold() for n in names)) != len(names):
        raise RuntimeError("Duplicate AT5 raster names")
    # 変換中に同名地図が追加された場合も、コピーの直前に再確認する。
    check_chart_available(destination, name)
    if shutil.disk_usage(destination).free < sum(p.stat().st_size for p in files):
        raise OSError("Not enough space for AT5 output")
    copied = []
    try:
        for file, target_name in zip(files, names):
            target = destination / target_name
            # 排他的に新規作成し、事前確認後に同名ファイルが作られても上書きしない。
            with target.open("xb") as stream:
                copied.append(target)
                with file.open("rb") as source:
                    shutil.copyfileobj(source, stream)
    except Exception:
        for file in copied:
            file.unlink(missing_ok=True)
        raise
