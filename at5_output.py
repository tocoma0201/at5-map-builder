"""変換エンジンに依存しないAT5の地図名と出力ファイルの扱い。"""
import re
import shutil


def validate_chart_name(chart):
    """AT5内部名とファイル名に使用できる地図名を確認する。"""
    if not re.fullmatch(r"[A-Za-z0-9-]{1,24}", chart) or not re.search("[A-Za-z]", chart):
        raise ValueError("Chart name: 1–24 ASCII letters/digits/hyphens, at least one letter")
    return chart


def copy_outputs(files, destination, name):
    """検証済みのAT5を改名せずコピーし、失敗時は今回の出力だけを削除する。"""
    files = list(files)
    if list(destination.glob(f"_3DTexture_{name}_*.at5")):
        raise RuntimeError("AT5 chart name already exists. Choose a different name or manually remove the old chart.")
    if shutil.disk_usage(destination).free < sum(p.stat().st_size for p in files):
        raise OSError("Not enough space for AT5 output")
    copied = []
    try:
        for file in files:
            target = destination / file.name
            # 排他的に新規作成し、事前確認後に同名ファイルが作られても上書きしない。
            with target.open("xb") as stream:
                copied.append(target)
                with file.open("rb") as source:
                    shutil.copyfileobj(source, stream)
    except Exception:
        for file in copied:
            file.unlink(missing_ok=True)
        raise
