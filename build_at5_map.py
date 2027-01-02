#!/usr/bin/env python3
"""選択範囲の地理院タイルをAT5へ変換し、指定先に出力する。"""
import argparse
from contextvars import ContextVar
import json
import re
import subprocess
import sys
from pathlib import Path

from map_providers import BASE_MAPS, TILE_SOURCES
from at5_output import (chart_snapshot, chart_signature, publish_outputs,
                        prefixed_raster_name, source_notice_filename)
from configure_imc_keyhole_sap import configure_keyhole_sap
from configure_imc_raster_sap import configure_sap, find_raster_template


# 既存の成果物と重ならない連番の作業名を決める。
def next_run_number(output_dir, resolution_label):
    number = 1
    while True:
        suffix = f"batch-{number:02d}"
        sap = output_dir / f"raster-{resolution_label}-{suffix}.sap"
        work = output_dir / f"imc-output-{resolution_label}-{suffix}"
        keyhole_sap = output_dir / f"keyhole-{suffix}.sap"
        if not sap.exists() and not work.exists() and not keyhole_sap.exists():
            return suffix, sap, work, keyhole_sap
        number += 1


# Androidの同一プロセス実行だけを切り替える。PCとCLIの既定値は変更しない。
script_runner = ContextVar('at5_script_runner', default=None)

# 外部コマンドを表示して実行し、失敗時は処理を中断する。
def run(command, *, cwd=None):
    print("+", subprocess.list2cmdline([str(part) for part in command]), flush=True)
    runner = script_runner.get()
    result = runner(command, cwd=cwd) if runner else subprocess.run(command, cwd=cwd)
    if result.returncode:
        raise RuntimeError(f"コマンド失敗 (exit={result.returncode})")
    return result


# IMCをバッチモードで起動し、ログから完了を確認する。
def run_imc(imc_exe, sap_path, log_path):
    try:
        result = subprocess.run(
            [str(imc_exe), "-b", str(sap_path), str(log_path)],
            cwd=imc_exe.parent,
        )
    except OSError as exc:
        raise RuntimeError(f"IMCを起動できません: {exc}") from exc
    if result.returncode:
        log_tail(log_path)
        raise RuntimeError(f"IMC CLIが終了コード {result.returncode} で終了しました")
    if not log_path.is_file():
        raise RuntimeError(f"IMCログが作成されませんでした: {log_path}")
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    if "Process Complete!" not in log_text:
        log_tail(log_path)
        raise RuntimeError("IMCログにProcess Complete!がありません")
    return log_text


# IMCログの末尾をエラー調査用に表示する。
def log_tail(path, lines=50):
    if not path.is_file():
        print(f"IMCログがありません: {path}", file=sys.stderr)
        return
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print("\n".join(text[-lines:]), file=sys.stderr)


# 生成地図に使ったデータの出典と注意事項を、AT5と一緒に保存する。
def write_source_notice(destination, prefix, metadata):
    base = TILE_SOURCES.get(metadata.get("base_map"), {})
    base_name = base.get("notice_name", metadata.get("base_map", "不明"))
    sources = [(base_name, metadata.get("attribution", ""),
                metadata.get("base_source_information_url", ""))]
    overlay = {}
    if metadata.get("lake_contours") or metadata.get("overlay_source"):
        overlay = TILE_SOURCES.get(metadata.get("overlay_source") or "lake_contours", {})
        sources.append((overlay.get("notice_name", metadata.get("overlay_source", "")),
                        metadata.get("overlay_attribution", overlay.get("attribution", "")),
                        metadata.get("overlay_source_information_url", overlay.get("information_url", ""))))

    lines = [
        "地図データの出典・利用上の注意 / Map data sources and use notice",
        "",
        f"地図名 / Map name: {prefix or '(未指定 / not specified)'}",
        f"ビルド日時 UTC / Build generated at UTC: {metadata.get('build_generated_at_utc', '不明 / unknown')}",
        "（ビルド日時は画像の撮影日やデータ更新日ではありません。）",
        "(The build timestamp is not the imagery capture date or source-data update date.)",
        f"範囲（南, 西, 北, 東）/ Bounds (south, west, north, east): {metadata.get('requested_bbox', '不明 / unknown')}",
        f"出力ズーム / Output zoom: ZL{metadata.get('zoom', '不明 / unknown')}",
        *([f"変換エンジン / Conversion backend: {metadata['conversion_backend']}"] if metadata.get("conversion_backend") else []),
        "",
        "出典 / Sources:",
    ]
    for name, credit, info_url in sources:
        lines.append(f"- {name}: {credit}")
        if info_url:
            lines.append(f"  利用条件・情報 / Terms and information: {info_url}")
    if metadata.get("local_nodata"):
        lines.append("ローカル航空写真の欠落・透明部分は黒背景です / Missing/transparent imagery is rendered on black.")
    lines.extend(base.get("notices", []))
    lines.extend(overlay.get("notices", []))
    lines.extend([
        "",
        "権利・利用条件 / Rights and terms:",
        "この記録は出典情報を示すもので、利用許諾や法令上の手続きが不要であることを保証しません。利用者は対象地域・タイルごとの最新の利用条件、必要な申請、出典表示要件を確認してください。",
        "This notice records the data sources; it does not grant permission or establish legal compliance. The user must check current terms, required permissions, and attribution rules for the relevant area and tiles.",
        "",
        "安全・精度 / Safety and accuracy:",
        "生成地図は正式な航海用海図ではありません。位置・海岸線・水深・障害物の正確性、完全性、最新性、機器との適合性を保証しません。利用者自身が内容と機器上の表示を確認し、航行を含む利用を判断してください。",
        "Generated maps are not official navigational charts. Accuracy, completeness, currency, or compatibility with any device is not guaranteed. The user must verify the map and its display on the device and decide whether and how to use it, including for navigation.",
        "",
        "責任の制限 / Limitation of liability:",
        "適用法令で認められる範囲で、本ツールの提供者は、生成地図の利用または利用不能から生じる損害について責任を負いません。この記載は、適用法令により制限できない責任を除外するものではありません。",
        "To the extent permitted by applicable law, the tool's providers disclaim liability for damages arising from use or inability to use generated maps. This does not exclude liability that cannot be limited under applicable law.",
        "",
    ])
    filename = source_notice_filename(prefix, metadata)
    target = destination / filename
    temp = target.with_name(target.name + ".tmp")
    try:
        temp.write_text("\n".join(lines), encoding="utf-8")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"出典・注意事項を保存: {target}")
    return target


# PGWが未回転の6行形式で出力されたことを確認する。
def validate_pgw(path):
    values = [float(line.strip()) for line in path.read_text(encoding="ascii").splitlines()]
    if len(values) != 6 or not all(map(lambda value: abs(value) < float("inf"), values)):
        raise ValueError(f"Keyhole Modeが有効なPGWを出力していません: {path}")
    if values[1] != 0 or values[2] != 0:
        raise ValueError(f"未回転PGWではありません: {path}")


# KMLをKeyhole Modeで処理し、各画像に対応するPGWを生成する。
def make_keyhole_pgws(imc_exe, template_sap, source_folder, output_dir, run_tag, chunks):
    kml_path = source_folder / "map_overlays.kml"
    keyhole_sap = output_dir / f"keyhole-highres-{run_tag}.sap"
    keyhole_log = output_dir / f"keyhole-highres-{run_tag}.log"
    configure_keyhole_sap(template_sap, kml_path, keyhole_sap)

    pgw_paths = [source_folder / (Path(chunk["png"]).stem + ".pgw") for chunk in chunks]
    # 前回の試行で作られたPGWを退避し、Keyhole Modeが今回出力したことを確認する。
    previous = {path: path.read_bytes() if path.exists() else None for path in pgw_paths}
    for path in pgw_paths:
        path.unlink(missing_ok=True)
    try:
        run_imc(imc_exe, keyhole_sap, keyhole_log)
        for path in pgw_paths:
            if not path.is_file():
                raise RuntimeError(f"Keyhole ModeがPGWを生成しませんでした: {path.name}")
            validate_pgw(path)
    except Exception:
        log_tail(keyhole_log)
        for path, data in previous.items():
            path.unlink(missing_ok=True)
            if data is not None:
                path.write_bytes(data)
        raise
    print(f"Keyhole ModeでPGW {len(pgw_paths)}枚を生成しました")


# 画像取得からIMC変換、AT5検証、指定先へのコピーまでを制御する。
def validate_at5_output(work_dir, metadata_path, source_folder, finest, coarsest, decoder_exe, *, resolution_policy="strict"):
    """AT5の出力先へのコピーは、検証が正常終了してから行う。"""
    root = Path(__file__).resolve().parent
    report = work_dir.parent / (work_dir.name + "-validation.json")
    command = [sys.executable, str(root / "at5_validator.py"),
               "--input", str(work_dir), "--expected", str(metadata_path),
               "--source-dir", str(source_folder), "--finest", str(int(finest)),
               "--coarsest", str(int(coarsest)), "--report", str(report),
               "--resolution-policy", resolution_policy]
    decoder_args = (["--native"] if decoder_exe == "native" else
                    ["--decoder-exe", str(decoder_exe)] if decoder_exe else [])
    run(command + decoder_args, cwd=root)
    print(f"AT5 validation report: {report}", flush=True)
    if resolution_policy == "imc-max-bound":
        omitted = json.loads(report.read_text(encoding="utf-8"))["resolution_validation"]["omitted_coarse"]
        if omitted:
            print(f"注意: IMCの未生成の粗い解像度 (m/px): {omitted}。生成済み全層を検証しました。", flush=True)
    return report


def open_completed_at5_viewer(work_dir, decoder_exe):
    """ビルド全体の正常終了後にのみ生成済み地図を表示する。"""
    root = Path(__file__).resolve().parent
    viewer_dir = work_dir.parent / (work_dir.name + "-viewer")
    command = [sys.executable, str(root / "at5_map_viewer.py"),
               "--input", str(work_dir), "--out", str(viewer_dir)]
    decoder_args = (["--native"] if decoder_exe == "native" else
                    ["--decoder-exe", str(decoder_exe)] if decoder_exe else [])
    try:
        run(command + decoder_args, cwd=root)
    except (OSError, RuntimeError) as exc:
        print(f"AT5 Viewer warning (build already completed): {exc}", flush=True)



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", nargs=4, type=float,
                        metavar=("SOUTH", "WEST", "NORTH", "EAST"),
                        help="任意の範囲を指定（南 緯度、西 経度、北 緯度、東 経度）")
    parser.add_argument("--output-dir", type=Path,
                        help="地図画像の生成先（既存PNGは再利用）")
    parser.add_argument("--zoom", type=int, default=15,
                        help="地図タイルのズームレベル（標準15）")
    parser.add_argument("--base-map", choices=BASE_MAPS, default="standard",
                        help="背景地図")
    parser.add_argument("--lake-contours", action="store_true",
                        help="湖沼図（等深線）を背景地図に重ねる")
    parser.add_argument("--margin-nm", type=float, default=0,
                        help="地図範囲の四辺に加える余白（海里、標準0＝現行範囲）")
    parser.add_argument("--template-sap", type=Path,
                        default=None,
                        help="上級者向け: IMC付属設定の自動検出に代えて設定ファイルを指定")
    parser.add_argument("--backend", choices=("imc", "seabathy", "native", "native-stage"), default=None, help="既定は内製Python。従来の --imc-exe 指定もIMCとして扱う")
    parser.add_argument("--decoder-exe", type=Path, help="Optional external diagnostic verifier (sat2at5 v1.5.0)")
    parser.add_argument("--view-at5", action="store_true", help="Open a decoded AT5 browser overview after successful build and output")
    parser.add_argument("--seabathy-exe", type=Path, help="SeaBathy program/sat2at5.exe")
    parser.add_argument("--imc-exe", type=Path,
                        default=None, help="InsightMapCreator.exeの場所（IMC選択時のみ）")
    parser.add_argument("--refresh", action="store_true",
                        help="既存PNGやタイルキャッシュを再利用せず、地図を再取得する")
    parser.add_argument("--max-tiles", type=int, default=1000,
                        help="タイル数超過時に警告する目安（超過しても処理を続行。標準1000）")
    parser.add_argument("--min-resolution", type=float, default=1)
    parser.add_argument("--max-resolution", type=float, default=8192)
    parser.add_argument("--filter-alpha", type=int, default=0,
                        help="Raster Filter Alpha（標準0）")
    parser.add_argument("--filter-image-boundary",
                        action=argparse.BooleanOptionalAction, default=True,
                        help="IMCの画像境界フィルターを有効化（標準）")
    parser.add_argument("--copy-to", type=Path,
                        help="Build成功後にAT5と出典・利用上の注意ファイルをコピーするフォルダー")
    parser.add_argument("--overwrite", action="store_true", help="Replace the existing chart set only after successful conversion and validation")
    parser.add_argument("--expected-chart", help=argparse.SUPPRESS)
    parser.add_argument("--at5-prefix", default="",
                        help="AT5名の先頭文字とTi2用Atlas Description（例: Map01）")
    parser.add_argument("--confirm-imagery-rights", action="store_true", help="Confirm source rights for the selected imagery area before download/conversion")
    parser.add_argument("--local-imagery", type=Path, help="ローカルGeoTIFFフォルダー")
    parser.add_argument("--imagery-credit", help="ローカル画像の出典・権利者")
    args = parser.parse_args(argv)
    # 既存のIMCコマンドとの互換性を残し、通常は内製を使う。
    if args.backend is None:
        args.backend = "imc" if args.imc_exe else "native"
    if args.local_imagery:
        from local_imagery import RIGHTS_ERROR
        if not args.confirm_imagery_rights:
            parser.error(RIGHTS_ERROR)
        if args.base_map != "standard" or args.lake_contours:
            parser.error("Local imagery cannot be combined with online sources or contours")
    elif args.imagery_credit:
        parser.error("--imagery-credit requires --local-imagery")
    if TILE_SOURCES[args.base_map].get("rights_confirmation") and not args.confirm_imagery_rights:
        parser.error(TILE_SOURCES[args.base_map]["rights_error"])
    if args.at5_prefix and not re.fullmatch(r"[A-Za-z0-9-]{1,32}", args.at5_prefix):
        parser.error("--at5-prefixは半角英数字とハイフンの1〜32文字で指定してください")
    if args.backend == "native-stage":
        if args.copy_to or args.view_at5:
            parser.error("native-stage is not an AT5 chart; use at5_native.py preview, no SD copy")
        if args.filter_alpha != 0 or not args.filter_image_boundary:
            parser.error("native-stage does not support IMC raster filtering options")
    if args.backend == "native":
        from at5_output import validate_chart_name
        try:
            validate_chart_name(args.at5_prefix)
        except ValueError as exc:
            parser.error(str(exc))
        if args.filter_alpha != 0 or not args.filter_image_boundary:
            parser.error("Native AT5 does not support IMC raster filtering options")
    if args.backend == "imc" and not args.imc_exe:
        parser.error("--imc-exe でInsightMapCreator.exeの場所を指定してください")
    if args.backend == "seabathy":
        if not args.seabathy_exe or not args.at5_prefix:
            parser.error("SeaBathy requires --seabathy-exe and --at5-prefix")
        from seabathy_backend import validate_project_name
        try:
            validate_project_name(args.at5_prefix)
        except ValueError as exc:
            parser.error(str(exc))
        if args.filter_alpha != 0 or not args.filter_image_boundary:
            parser.error("SeaBathy does not support IMC raster filtering options")
    supported_resolutions = {float(2 ** exponent) for exponent in range(14)}
    if (args.min_resolution not in supported_resolutions
            or args.max_resolution not in supported_resolutions
            or args.max_resolution < args.min_resolution):
        parser.error("Resolutionは1〜8192の2の累乗で、MaxはMin以上にしてください")

    root = Path(__file__).resolve().parent
    destination = args.copy_to.resolve() if args.copy_to else None
    if destination is not None and not destination.is_dir():
        parser.error(f"コピー先フォルダーがありません（SDカード接続・ドライブ文字を確認）: {destination}")
    bbox = args.bbox or (35.140, 139.130, 35.330, 139.590)
    old_chart = {}
    notice_name = None
    if destination is not None:
        from build_map_raster import expand_bbox_nm
        notice_name = source_notice_filename(args.at5_prefix, {
            "base_map": "local_imagery" if args.local_imagery else args.base_map,
            "zoom": args.zoom, "requested_bbox": expand_bbox_nm(bbox, args.margin_nm),
        })
        old_chart = chart_snapshot(destination, args.at5_prefix, notice_name)
        if args.expected_chart and args.expected_chart != chart_signature(
                destination, args.at5_prefix, notice_name, old_chart):
            raise RuntimeError("Output chart changed. Please confirm and build again.")
        if old_chart and not args.overwrite:
            # 編集コマンド・手動CLIでも実際の出力先を確認。非対話実行は明示フラグ必須。
            if sys.stdin.isatty() and sys.stdout.isatty() and not args.expected_chart:
                print(f"既存の地図 / Existing chart: {args.at5_prefix or '(unnamed)'}: {destination}")
                print("\n".join(sorted(old_chart)))
                if input("Replace after successful build? [y/N]: ").strip().lower() != "y":
                    raise RuntimeError("Chart replacement cancelled.")
            else:
                raise RuntimeError(f"AT5 chart name already exists: {destination}\n"
                                   + "\n".join(sorted(old_chart))
                                   + "\nConfirm replacement or use --overwrite.")
    bbox_tag = "-".join(("m" if v < 0 else "p") + f"{round(abs(v)*1_000_000):09d}" for v in bbox)
    source_tag = args.base_map
    if args.local_imagery:
        import hashlib
        # 同じ座標でも別フォルダーの画像と出力先を分離する。
        source_tag = "local-" + hashlib.sha256(str(args.local_imagery.resolve()).encode()).hexdigest()[:12]
    if args.lake_contours:
        source_tag += "-lake"
    default_output = Path("builds") / f"map-{source_tag}-z{args.zoom}-{bbox_tag}"
    if args.margin_nm:
        default_output = Path(f"{default_output}-margin-{args.margin_nm:g}nm")
    output_dir = (root / (args.output_dir or default_output)).resolve()
    if args.backend == "seabathy":
        seabathy_exe = args.seabathy_exe.expanduser().resolve()
        if not seabathy_exe.is_file():
            raise FileNotFoundError(f"SeaBathy converter not found: {seabathy_exe}")
    elif args.backend == "imc":
        imc_exe = args.imc_exe.expanduser().resolve()
        if not imc_exe.is_file():
            raise FileNotFoundError(f"IMCがありません: {imc_exe}")
        template_sap = (
            args.template_sap.expanduser().resolve()
            if args.template_sap
            else find_raster_template(imc_exe)
        )
        if not template_sap.is_file():
            raise FileNotFoundError(f"IMCの設定ファイルがありません: {template_sap}")
        print(f"IMC付属の設定を使用: {template_sap}")
    from at5_decoder import verifier_path
    decoder_exe = verifier_path(args.decoder_exe) if args.decoder_exe else "native"
    source_folder = output_dir / "imc-input"

    raster_command = [
        sys.executable, str(root / "build_map_raster.py"),
        "--max-tiles", str(args.max_tiles),
        "--margin-nm", str(args.margin_nm),
        "--zoom", str(args.zoom),
        "--base-map", args.base_map,
        "--out", str(output_dir),
    ]
    raster_command.extend(["--bbox", *[str(value) for value in bbox]])
    if args.local_imagery:
        raster_command.extend(["--local-imagery", str(args.local_imagery.resolve())])
        if args.imagery_credit:
            raster_command.extend(["--imagery-credit", args.imagery_credit])
    if args.confirm_imagery_rights:
        raster_command.append("--confirm-imagery-rights")
    if args.lake_contours:
        raster_command.append("--lake-contours")
    if args.refresh:
        raster_command.append("--refresh")
    run(raster_command, cwd=root)

    metadata = json.loads((output_dir / "source-metadata.json").read_text(encoding="utf-8"))
    if metadata.get("complete") is not True:
        raise RuntimeError("PNG生成が未完了です")
    for chunk in metadata["chunks"]:
        png_path = source_folder / chunk["png"]
        if not png_path.is_file():
            raise FileNotFoundError(f"入力PNGがありません: {png_path}")

    if args.backend in ("native", "native-stage"):
        from at5_native import convert
        from tempfile import mkdtemp
        job = Path(mkdtemp(prefix="native-stage-", dir=output_dir))
        target = job / "map.at5stage"
        result = convert(metadata, source_folder, target, int(args.min_resolution), int(args.max_resolution))
        (job / "validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        if args.backend == "native-stage":
            print(f"Native raster stage: {target} (NOT an AT5 device chart)")
            return
        from at5_writer import export_at5
        work_dir = job / "at5"
        files = export_at5(target, work_dir, args.at5_prefix)
        validate_at5_output(work_dir, output_dir / "source-metadata.json", source_folder,
                            args.min_resolution, args.max_resolution, "native")
        notice_dir = destination if destination is not None else work_dir
        metadata["conversion_backend"] = "Native Python Atlas v12"
        notice = write_source_notice(work_dir, args.at5_prefix, metadata)
        if destination is not None:
            publish_outputs([(p, prefixed_raster_name(p.name, args.at5_prefix)) for p in files]
                            + [(notice, notice.name)], destination, args.at5_prefix,
                            old_chart, notice_name)
        print(f"Native AT5 conversion completed: {notice_dir}")
        print("Check the generated chart on your device; not for navigation.")
        if args.view_at5:
            open_completed_at5_viewer(work_dir, "native")
        return

    if args.backend == "seabathy":
        from tempfile import mkdtemp
        from seabathy_backend import make_mbtiles, convert
        job = Path(mkdtemp(prefix="seabathy-", dir=output_dir))
        mbtiles = make_mbtiles(job / "map.mbtiles", source_folder, metadata, args.at5_prefix)
        work_dir = job / "at5"
        files = convert(seabathy_exe, mbtiles, work_dir, args.at5_prefix,
                        args.zoom, args.min_resolution, args.max_resolution)
        validate_at5_output(work_dir, output_dir / "source-metadata.json", source_folder,
                            args.min_resolution, args.max_resolution, decoder_exe)
        notice_dir = destination if destination is not None else work_dir
        metadata["conversion_backend"] = "SeaBathy AT5 Chart Maker"
        notice = write_source_notice(work_dir, args.at5_prefix, metadata)
        if destination is not None:
            publish_outputs([(p, prefixed_raster_name(p.name, args.at5_prefix)) for p in files]
                            + [(notice, notice.name)], destination, args.at5_prefix,
                            old_chart, notice_name)
        print(f"SeaBathy conversion completed: {notice_dir}")
        print("Check the generated chart on your device; not for navigation.")
        if args.view_at5:
            open_completed_at5_viewer(work_dir, decoder_exe)
        return

    resolution_label = f"{args.min_resolution:g}-{args.max_resolution:g}"
    run_tag, raster_sap, work_dir, _ = next_run_number(output_dir, resolution_label)
    make_keyhole_pgws(imc_exe, template_sap, source_folder, output_dir,
                      run_tag, metadata["chunks"])

    configure_sap(
        template_sap, raster_sap, work_dir, None,
        source_folder=source_folder,
        min_resolution=args.min_resolution,
        max_resolution=args.max_resolution,
        filter_alpha=args.filter_alpha,
        filter_image_boundary=args.filter_image_boundary,
        atlas_description=f"M={args.at5_prefix}" if args.at5_prefix else None,
    )
    raster_log = output_dir / f"imc-highres-{resolution_label}-{run_tag}.log"
    run_imc(imc_exe, raster_sap, raster_log)

    at5_files = list(work_dir.rglob("*.at5")) if work_dir.is_dir() else []
    if not at5_files:
        log_tail(raster_log)
        raise RuntimeError("Build完了ログはありますがAT5がありません")

    inspector = root / "inspect_imc_output.py"
    run([sys.executable, str(inspector), "--work-dir", str(work_dir)], cwd=root)
    # 従来のIMCは粗い解像度を省略する場合がある。生成済み全層の検証は必須。
    validate_at5_output(work_dir, output_dir / "source-metadata.json", source_folder,
                        args.min_resolution, args.max_resolution, decoder_exe,
                        resolution_policy="imc-max-bound")
    if args.copy_to:
        if not destination.is_dir():
            raise FileNotFoundError(f"Build後にコピー先が見つかりません: {destination}")
        expected_resolutions = set()
        resolution = float(args.min_resolution)
        while resolution <= args.max_resolution + 1e-9:
            expected_resolutions.add(resolution)
            resolution *= 2

        files_by_resolution = {}
        resolution_by_source = {}
        for path in at5_files:
            marker = "_3DTexture_"
            if not path.name.startswith(marker) or not path.name.endswith(".at5"):
                raise RuntimeError(
                    f"想定外のAT5ファイル名があるためコピーを中止します: {path.name}"
                )
            parts = path.name[len(marker):-4].split("_")
            level = None
            index = None
            # IMCがWork Directory名を挿入する場合があるため、
            # 末尾側から解像度と分割番号を読み取る。
            if len(parts) >= 2 and parts[-1].isdigit():
                try:
                    candidate = float(parts[-2])
                except ValueError:
                    candidate = None
                if candidate in expected_resolutions:
                    level = candidate
                    index = parts[-1]
            if level is None:
                try:
                    candidate = float(parts[-1])
                except (ValueError, IndexError):
                    candidate = None
                if candidate in expected_resolutions:
                    level = candidate
            if level is None:
                raise RuntimeError(
                    f"AT5名から想定解像度を読み取れません: {path.name}"
                )
            resolution_by_source[path] = (level, index)
            files_by_resolution.setdefault(level, []).append((index, path))

        actual_resolutions = set(files_by_resolution)
        missing_resolutions = expected_resolutions - actual_resolutions
        if missing_resolutions:
            missing = ", ".join(f"{value:g}" for value in sorted(missing_resolutions))
            print(
                "注意: IMCが一部の解像度レベルを出力しませんでした。"
                f"生成済みのAT5をコピーします。未出力=[{missing}]"
            )

        for level, entries in files_by_resolution.items():
            indices = [index for index, _ in entries]
            if len(entries) > 1:
                if any(index is None for index in indices):
                    raise RuntimeError(
                        f"分割AT5と通常AT5が混在しているためコピーを中止します: {level:g}"
                    )
                numeric_indices = sorted(int(index) for index in indices)
                if numeric_indices != list(range(len(numeric_indices))):
                    raise RuntimeError(
                        f"AT5分割番号が連続していないためコピーを中止します: {level:g}"
                    )
        names_by_source = {}
        for source in at5_files:
            level, index = resolution_by_source[source]
            level_name = f"{level:g}"
            index_suffix = f"_{int(index)}" if index is not None else ""
            names_by_source[source] = (
                f"{args.at5_prefix}_3DTexture_{level_name}{index_suffix}.at5"
            )
        notice = write_source_notice(work_dir, args.at5_prefix, metadata)
        if notice.name != notice_name:
            raise RuntimeError("Source notice name changed during build.")
        publish_outputs(list(names_by_source.items()) + [(notice, notice.name)],
                        destination, args.at5_prefix, old_chart, notice_name)
        print(f"コピー完了: {destination}")
    else:
        notice_dir = at5_files[0].parent if at5_files else work_dir
        write_source_notice(notice_dir, args.at5_prefix, metadata)
        print("コピー先は指定されていません。AT5と出典記録はBuildフォルダー内にあります。")
    print(f"Build成功: {work_dir / 'BoundAT5s'}")
    if args.view_at5:
        open_completed_at5_viewer(work_dir, decoder_exe)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("エラー:", exc, file=sys.stderr)
        sys.exit(1)
