"""変換エンジンに依存しないAT5の地図名と出力ファイルの扱い。"""
import re
import shutil
from pathlib import Path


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


def source_notice_filename(prefix, metadata):
    if prefix:
        return f"{prefix}_SOURCE_NOTICES.txt"
    bounds_tag = "-".join(
        ("m" if value < 0 else "p") + f"{round(abs(value)*1_000_000):09d}"
        for value in metadata.get("requested_bbox", [])
    )
    return (f"{metadata.get('base_map', 'map')}-z{metadata.get('zoom', 'unknown')}"
            f"-{bounds_tag}_SOURCE_NOTICES.txt")


def chart_snapshot(destination, name, notice_name=None):
    """既知の命名規則に一致する同名地図だけを対象にする。IMCの無名地図も扱う。"""
    if name and not re.fullmatch(r"[A-Za-z0-9-]{1,32}", name):
        raise ValueError("Invalid AT5 chart name")
    prefix = re.escape(name) + r"_3DTexture_"
    patterns = [prefix + r"\d+(?:_\d+)?\.at5"]
    # 数字だけの旧形式は無名IMCの分割AT5と区別できないため対象にしない。
    if re.search("[A-Za-z]", name):
        patterns.append(r"_3DTexture_" + re.escape(name) + r"_\d+(?:_\d+)?\.at5")
    pattern = re.compile("(?:" + "|".join(patterns) + ")", re.IGNORECASE)
    notice = notice_name or (f"{name}_SOURCE_NOTICES.txt" if name else None)
    result = {}
    for p in destination.iterdir():
        if not (pattern.fullmatch(p.name) or (notice and p.name.casefold() == notice.casefold())):
            continue
        if p.is_symlink() or not p.is_file():
            raise RuntimeError(f"Cannot replace a non-regular output file: {p}")
        stat = p.stat()
        result[p.name] = (stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_dev)
    return result


def chart_signature(destination, name, notice_name, snapshot):
    """UIの一回限りの承認を、出力先・名前・既存ファイルの状態に結び付ける。"""
    import hashlib
    import json
    info = [str(destination.resolve()), name.casefold(), notice_name.casefold(),
            sorted(snapshot.items())]
    return hashlib.sha256(json.dumps(info, ensure_ascii=False).encode("utf-8")).hexdigest()


def require_unchanged(destination, name, notice_name, expected):
    if chart_snapshot(destination, name, notice_name) != expected:
        raise RuntimeError("Output chart changed during build. Please confirm and build again.")


def check_chart_available(destination, name):
    if chart_snapshot(destination, name):
        raise RuntimeError("AT5 chart name already exists. Confirm replacement or choose a different name.")


def publish_outputs(entries, destination, name, expected, notice_name=None):
    """検証済みAT5と出典記録を一組で確定する。通常のI/O失敗時は旧地図を復元する。"""
    from tempfile import mkdtemp
    entries = list(entries)
    names = [target_name for _, target_name in entries]
    if not names or len({n.casefold() for n in names}) != len(names):
        raise RuntimeError("Missing or duplicate AT5 output names")
    if any(n != Path(n).name or "/" in n or "\\" in n for n in names):
        raise RuntimeError("Invalid AT5 output name")
    if shutil.disk_usage(destination).free < sum(p.stat().st_size for p, _ in entries):
        raise OSError("Not enough space for AT5 output (existing chart is retained)")
    # 同時に複数のBuilderが同じフォルダーへ出力する場合の競合を防ぐ。
    lock = destination / ".at5-publish.lock"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise RuntimeError(f"Another output operation or interrupted recovery exists: {lock}") from exc
    job = None
    moved = []
    published = []
    retain_backup = False
    try:
        require_unchanged(destination, name, notice_name, expected)
        job = Path(mkdtemp(prefix=".at5-publish-", dir=destination))
        new_dir = job / "new"
        old_dir = job / "backup"
        new_dir.mkdir()
        old_dir.mkdir()
        # コピー失敗や容量不足では既存ファイルに一切触れない。
        for source, target_name in entries:
            shutil.copy2(source, new_dir / target_name)
        require_unchanged(destination, name, notice_name, expected)
        for filename in expected:
            (destination / filename).rename(old_dir / filename)
            moved.append(filename)
        for target_name in names:
            target = destination / target_name
            if target.exists() or target.is_symlink():
                raise RuntimeError(f"Output file appeared during publishing: {target}")
            (new_dir / target_name).rename(target)
            published.append(target_name)
    except BaseException as exc:
        recovery_errors = []
        for filename in reversed(published):
            try:
                (destination / filename).unlink()
            except OSError as error:
                recovery_errors.append(str(error))
        for filename in reversed(moved):
            try:
                target = destination / filename
                if target.exists() or target.is_symlink():
                    raise OSError(f"Recovery target already exists: {target}")
                (job / "backup" / filename).rename(target)
            except OSError as error:
                recovery_errors.append(str(error))
        if recovery_errors:
            retain_backup = True
            raise RuntimeError(f"AT5 output failed; recovery files retained at {job}: "
                               + "; ".join(recovery_errors)) from exc
        raise
    finally:
        # 復元不能時はバックアップ・ロックを残し、次の変換による破壊を防ぐ。
        if not retain_backup:
            try:
                if job is not None:
                    shutil.rmtree(job)
                lock.rmdir()
            except OSError as exc:
                print(f"AT5 output cleanup warning: {exc}")
    for target_name in names:
        print(f"出力先へコピー: {target_name}")


def copy_outputs(files, destination, name):
    """検証用ツールからの新規コピー。既存地図の上書きは行わない。"""
    validate_chart_name(name)
    entries = [(p, prefixed_raster_name(p.name, name)) for p in files]
    check_chart_available(destination, name)
    publish_outputs(entries, destination, name, {})
