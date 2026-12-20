#!/usr/bin/env python3
"""IMC 0.7.4 Raster ModeのSAPへ出力先とRaster Filter SHPを設定する。

SAPの未知フィールドは保持し、Raster modeのWork DirectoryとRaster Filter Shapefileだけを更新する。
"""
import argparse
import hashlib
import os
import struct
import sys
try:
    import zipfile64.zipfile as zipfile
except ImportError:
    import zipfile
from pathlib import Path


MAGIC = b"GPB2"


class ImcConfigurationError(FileNotFoundError):
    """UIへ翻訳キーとパスを渡し、従来の日本語診断はログに残す。"""

    def __init__(self, message, error_key, paths=()):
        super().__init__(message)
        self.error_key = error_key
        self.paths = [str(path) for path in paths]


# Protobufの可変長整数を読み取る。
def read_varint(data, pos):
    value = 0
    shift = 0
    while pos < len(data):
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7
        if shift >= 70:
            raise ValueError("varintが長すぎます")
    raise ValueError("varintが途中で終わっています")


# 整数をProtobufの可変長整数形式へ変換する。
def encode_varint(value):
    if value < 0:
        raise ValueError("varintは非負整数である必要があります")
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


# Protobufの各フィールドを解析し、未知フィールドも順序を保って記録する。
def parse_fields(data):
    """Protobufの各フィールドを解析し、未知フィールドも含めて順序を保つ。"""
    fields = []
    pos = 0
    while pos < len(data):
        start = pos
        key, pos = read_varint(data, pos)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise ValueError("不正なProtobuf field number 0")
        if wire == 0:
            value_start = pos
            _, pos = read_varint(data, pos)
            value = data[value_start:pos]
        elif wire == 1:
            end = pos + 8
            if end > len(data):
                raise ValueError("fixed64が途中で終わっています")
            value = data[pos:end]
            pos = end
        elif wire == 2:
            length, pos = read_varint(data, pos)
            end = pos + length
            if end > len(data):
                raise ValueError("length-delimited fieldが途中で終わっています")
            value = data[pos:end]
            pos = end
        elif wire == 5:
            end = pos + 4
            if end > len(data):
                raise ValueError("fixed32が途中で終わっています")
            value = data[pos:end]
            pos = end
        else:
            raise ValueError(f"未対応のProtobuf wire type: {wire}")
        fields.append((number, wire, value, data[start:pos]))
    return fields


# length-delimited形式のフィールドを組み立てる。
def encode_length_field(number, value):
    return encode_varint((number << 3) | 2) + encode_varint(len(value)) + value


# 指定フィールドが一つだけあることを確認して値を置き換える。
def replace_single_length_field(message, number, new_value, label):
    fields = parse_fields(message)
    matches = [i for i, field in enumerate(fields)
               if field[0] == number and field[1] == 2]
    if len(matches) != 1:
        raise ValueError(f"{label}: field {number} が一つに特定できません")
    index = matches[0]
    replacement = (number, 2, new_value, encode_length_field(number, new_value))
    fields[index] = replacement
    return b"".join(field[3] for field in fields)


# 既存のlength-delimitedフィールドを更新し、なければ追加する。
def set_length_field(message, number, new_value, label):
    """既存のlength-delimited形式のフィールドを置き換え、なければ追加する。"""
    fields = parse_fields(message)
    matches = [i for i, field in enumerate(fields) if field[0] == number]
    if len(matches) > 1:
        raise ValueError(f"{label}: field {number} が複数あります")
    if matches:
        index = matches[0]
        field = fields[index]
        if field[1] != 2:
            raise ValueError(f"{label}: field {number} のwire typeが不正です")
        fields[index] = (
            number, 2, new_value, encode_length_field(number, new_value)
        )
        return b"".join(field[3] for field in fields)
    return message + encode_length_field(number, new_value)



# 既存のvarintフィールドを更新し、なければ追加する。
def set_varint_field(message, number, new_value, label):
    """既存のvarintフィールドを更新し、テンプレートにない場合は追加する。"""
    if new_value < 0:
        raise ValueError(f"{label}: 値は0以上にしてください")
    fields = parse_fields(message)
    matches = [i for i, field in enumerate(fields) if field[0] == number]
    if len(matches) > 1:
        raise ValueError(f"{label}: field {number} が複数あります")
    encoded = encode_varint((number << 3) | 0) + encode_varint(new_value)
    if matches:
        index = matches[0]
        if fields[index][1] != 0:
            raise ValueError(f"{label}: field {number} のwire typeが不正です")
        fields[index] = (number, 0, encode_varint(new_value), encoded)
        return b"".join(field[3] for field in fields)
    return message + encoded


# 指定varintフィールドを一意に特定して置き換える。
def replace_single_varint_field(message, number, new_value, label):
    if new_value < 0:
        raise ValueError(f"{label}: 値は0以上にしてください")
    fields = parse_fields(message)
    matches = [i for i, field in enumerate(fields)
               if field[0] == number and field[1] == 0]
    if len(matches) != 1:
        raise ValueError(f"{label}: field {number} が一つに特定できません")
    index = matches[0]
    encoded = encode_varint((number << 3) | 0) + encode_varint(new_value)
    fields[index] = (number, 0, encode_varint(new_value), encoded)
    return b"".join(field[3] for field in fields)

# 指定fixed32フィールドを一意に特定して浮動小数値へ置き換える。
def replace_single_fixed32_field(message, number, new_value, label):
    fields = parse_fields(message)
    matches = [i for i, field in enumerate(fields)
               if field[0] == number and field[1] == 5]
    if len(matches) != 1:
        raise ValueError(f"{label}: fixed32 field {number} が一つに特定できません")
    index = matches[0]
    value = struct.pack("<f", float(new_value))
    encoded = encode_varint((number << 3) | 5) + value
    fields[index] = (number, 5, value, encoded)
    return b"".join(field[3] for field in fields)

# 番号とwire形式で指定したフィールドが一つだけか確認する。
def one_field(fields, number, wire, label):
    matches = [f for f in fields if f[0] == number and f[1] == wire]
    if len(matches) != 1:
        raise ValueError(f"{label}: field {number} が一つに特定できません")
    return matches[0]


# IMC設定用にパス区切りを揃え、必要なら末尾スラッシュを付ける。
def normalize_imc_path(path, directory=False):
    value = str(Path(path).resolve()).replace("\\", "/")
    if directory:
        value = value.rstrip("/") + "/"
    return value


# 番号と値からvarintフィールドを組み立てる。
def encode_varint_field(number, value):
    return encode_varint((number << 3) | 0) + encode_varint(value)


# 番号と値からlittle-endian fixed32フィールドを組み立てる。
def encode_fixed32_field(number, value):
    return encode_varint((number << 3) | 5) + struct.pack("<f", float(value))


# 旧形式SAPから指定フィールドの値を一意に取り出す。
def _legacy_value(fields, number, wire, required=True):
    matches = [field for field in fields if field[0] == number and field[1] == wire]
    if len(matches) > 1 or (required and not matches):
        raise ValueError(f"旧形式SAP: field {number} を一つに特定できません")
    return matches[0][2] if matches else None


# 旧形式SAPのvarint値を読み、必要なら既定値を使う。
def _legacy_varint(fields, number, default=None):
    raw = _legacy_value(fields, number, 0, required=default is None)
    if raw is None:
        return default
    value, end = read_varint(raw, 0)
    if end != len(raw):
        raise ValueError(f"旧形式SAP: field {number} のvarintが不正です")
    return value


# 旧形式SAPに格納された長さ付き文字列の並びを読み取る。
def _legacy_strings(payload):
    """GPBf形式に格納された長さ付き文字列をUTF-8またはWindows-1252で読む。"""
    values = []
    pos = 0
    while pos < len(payload):
        length, pos = read_varint(payload, pos)
        end = pos + length
        if end > len(payload):
            raise ValueError("旧形式SAP: MCStringの長さが不正です")
        raw = payload[pos:end]
        pos = end
        try:
            values.append(raw.decode("utf-8"))
        except UnicodeDecodeError:
            values.append(raw.decode("cp1252"))
    return values


# 旧形式SAPの文字列をUTF-8、次にWindows-1252で復号する。
def _legacy_text(payload, label):
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return payload.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise ValueError(f"旧形式SAP: {label}の文字コードを読めません") from exc


# 旧GPBf形式のRaster SAPを現行GPB2形式へ変換する。
def upgrade_legacy_raster_sap(raw):
    """IMC 0.6.5.xのGPBf形式Raster SAPを0.7.4.xのGPB2形式へ変換する。"""
    if not raw.startswith(b"GPBf"):
        return raw
    declared_length, body_start = read_varint(raw, 4)
    body = raw[body_start:]
    if declared_length != len(body):
        raise ValueError("旧形式SAP: 宣言されたデータ長と実際の長さが一致しません")
    fields = parse_fields(body)
    mode = _legacy_varint(fields, 1)
    if mode not in (0, 1, 2, 3):
        raise ValueError(f"旧形式SAPのProcessing Modeが不正です: {mode}")
    # GPBfのSample SAPはProcessing ModeがRaster以外でも、Raster設定欄
    # (Min/Max、Work Directory、Raster Filter)を保持することがある。
    # 以下で必須Raster欄を検証し、生成側のModeはRaster(1)に固定する。
    source_list_raw = _legacy_value(fields, 3, 2, required=False)
    sources = _legacy_strings(source_list_raw) if source_list_raw is not None else []
    source = sources[0] if sources else ""
    work = _legacy_text(_legacy_value(fields, 7, 2), "Work Directory")
    raster_filter = _legacy_text(_legacy_value(fields, 8, 2), "Raster Filter")
    min_raw = _legacy_value(fields, 5, 5)
    max_raw = _legacy_value(fields, 6, 5)
    # GPBf形式ではIMC側の仕様により、この2つの浮動小数値がbig-endianで保存されています。
    minimum = struct.unpack(">f", min_raw)[0]
    maximum = struct.unpack(">f", max_raw)[0]

    atlas_version = _legacy_varint(fields, 13, 12)
    if atlas_version == 0:
        atlas_version = 12
    elif atlas_version == 1:
        atlas_version = 10
    if atlas_version not in (6, 7, 10, 12, 13):
        atlas_version = 12
    restricted_use = _legacy_varint(fields, 11, 0)
    restricted_store = _legacy_varint(fields, 12, 0)
    restriction = 2 if restricted_store else (1 if restricted_use else 0)
    project_naming = _legacy_varint(fields, 14, 0)
    map_wrapper = _legacy_varint(fields, 15, 0)
    mercator = _legacy_varint(fields, 16, 0)
    image_boundary = _legacy_varint(fields, 17, 0)
    cache = _legacy_varint(fields, 18, 0)
    imagery = _legacy_varint(fields, 19, 3)
    description_raw = _legacy_value(fields, 20, 2, required=False)
    description = description_raw or b""

    raster = (
        encode_length_field(1, source.encode("cp1252", errors="replace"))
        + encode_length_field(2, work.encode("cp1252", errors="replace"))
        + encode_fixed32_field(3, minimum)
        + encode_fixed32_field(4, maximum)
    )
    atlas = (
        encode_varint_field(1, atlas_version)
        + encode_varint_field(2, restriction)
        + encode_length_field(3, description)
        + encode_varint_field(4, project_naming)
        + encode_varint_field(5, map_wrapper)
    )
    raster_options = (
        encode_length_field(2, raster_filter.encode("cp1252", errors="replace"))
        + encode_varint_field(3, cache)
        + encode_varint_field(4, imagery)
        + encode_varint_field(5, mercator)
        + encode_varint_field(6, 0)
    )
    converted = (
        encode_varint_field(1, 1)
        + encode_length_field(3, raster)
        + encode_length_field(7, atlas)
        + encode_length_field(9, raster_options)
        + encode_varint_field(17, image_boundary)
    )
    return MAGIC + encode_varint(len(converted)) + converted


# 変換済みテンプレートを内容識別子付きのユーザーキャッシュへ保存する。
def _cache_template(raw, identity, filename):
    digest = hashlib.sha256(identity.encode("utf-8") + b"\0" + raw).hexdigest()[:16]
    cache_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AT5MapBuilder" / "imc-template-cache"
    cached = cache_root / f"{Path(filename).stem}-{digest}.sap"
    if not cached.is_file():
        cache_root.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(raw)
    return cached


# SAPデータが現行形式のRaster Mode設定か判定する。
def _is_raster_template_bytes(raw):
    """バイト列がIMC Raster Mode設定か確認する。"""
    try:
        if not raw.startswith(MAGIC):
            return False
        declared_length, body_start = read_varint(raw, len(MAGIC))
        body = raw[body_start:]
        if declared_length != len(body):
            return False
        fields = parse_fields(body)
        mode = one_field(fields, 1, 0, "SAP Processing Mode")
        mode_value, end = read_varint(mode[2], 0)
        if end != len(mode[2]) or mode_value != 1:
            return False
        raster = one_field(fields, 3, 2, "Raster Mode")[2]
        raster_fields = parse_fields(raster)
        one_field(raster_fields, 1, 2, "Raster Source Folder")
        one_field(raster_fields, 2, 2, "Raster Work Directory")
        one_field(raster_fields, 3, 5, "Raster Min Resolution")
        one_field(raster_fields, 4, 5, "Raster Max Resolution")
        # IMCのSample ZIPによってはKeyhole Mode入力欄やRaster Optionsがありません。
        # Raster Optionsはconfigure_sap内で追加または更新します。
        return True
    except (ValueError, IndexError):
        return False


# ファイルを読み、Raster Mode設定か判定する。
def is_raster_template(path):
    """ファイルが判別可能なIMC Raster Mode設定か確認する。"""
    try:
        return _is_raster_template_bytes(Path(path).read_bytes())
    except OSError:
        return False


# IMCフォルダーとSample ZIPからRaster Mode設定を探して必要なら変換する。
def find_raster_template(imc_exe):
    """IMC配布物のサンプルからRaster Mode設定を探す。ZIPは展開せず直接読み取る。"""
    exe_dir = Path(imc_exe).resolve().parent
    bases = (exe_dir, *list(exe_dir.parents)[:2])
    roots = []
    for base in bases:
        roots.extend((base / "IMC_Sample" / "Raster", base / "IMC_Sample"))

    candidates = []
    seen = set()
    sample_folders = []
    for root in roots:
        if not root.is_dir():
            continue
        sample_folders.append(root)
        try:
            for path in root.rglob("*.sap"):
                resolved = path.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    candidates.append(resolved)
        except OSError:
            continue
    for path in sorted(candidates, key=lambda item: (item.name.lower(), str(item).lower())):
        try:
            raw = path.read_bytes()
            normalized = upgrade_legacy_raster_sap(raw)
            if _is_raster_template_bytes(normalized):
                if normalized == raw:
                    return path
                return _cache_template(normalized, str(path.resolve()), path.name)
        except (OSError, ValueError, IndexError, struct.error):
            continue

    sample_archives = []
    for base in bases:
        if not base.is_dir():
            continue
        try:
            sample_archives.extend(
                path for path in base.iterdir()
                if path.is_file() and "sample" in path.name.casefold()
                and path.suffix.casefold() == ".zip"
            )
        except OSError:
            continue

    cache_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AT5MapBuilder" / "imc-template-cache"
    archive_details = []
    for archive in sorted(set(sample_archives), key=lambda item: item.name.casefold()):
        try:
            with zipfile.ZipFile(archive) as bundle:
                archive_members = bundle.infolist()
                members = sorted(
                    (info for info in archive_members
                     if not info.is_dir() and info.filename.casefold().endswith(".sap")),
                    key=lambda info: info.filename.casefold(),
                )
                if not members:
                    nested_zips = [
                        info.filename for info in archive_members
                        if not info.is_dir() and info.filename.casefold().endswith(".zip")
                    ]
                    archive_details.append(
                        f"{archive.name}: .sapなし"
                        + (f"、ZIP内ZIP={', '.join(nested_zips[:5])}" if nested_zips else "")
                    )
                for info in members:
                    raw = bundle.read(info)
                    try:
                        normalized = upgrade_legacy_raster_sap(raw)
                    except (ValueError, IndexError, struct.error) as exc:
                        archive_details.append(
                            f"{archive.name}!{info.filename}: "
                            f"signature={raw[:4]!r}, SAP変換失敗 ({exc})"
                        )
                        continue
                    valid = _is_raster_template_bytes(normalized)
                    conversion = "、GPBfからGPB2へ変換" if normalized != raw else ""
                    archive_details.append(
                        f"{archive.name}!{info.filename}: "
                        f"signature={raw[:4]!r}, Raster Mode判定={'OK' if valid else 'NG'}{conversion}"
                    )
                    if not valid:
                        continue
                    if normalized == raw:
                        digest = hashlib.sha256(
                            str(archive.resolve()).encode("utf-8") + b"\\0"
                            + info.filename.encode("utf-8") + b"\\0" + raw
                        ).hexdigest()[:16]
                        cached = cache_root / f"{archive.stem}-{digest}-{Path(info.filename).name}"
                        if not cached.is_file():
                            cache_root.mkdir(parents=True, exist_ok=True)
                            cached.write_bytes(normalized)
                        return cached
                    return _cache_template(
                        normalized, f"{archive.resolve()}!{info.filename}", Path(info.filename).name
                    )
        except NotImplementedError as exc:
            archive_details.append(
                f"{archive.name}: ZIP圧縮方式をPython標準機能で読めません ({exc})。"
                "setup.ps1を実行してZIP対応を追加してください"
            )
            continue
        except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
            archive_details.append(f"{archive.name}: 読み取り失敗 ({exc})")
            continue

    if sample_archives or sample_folders:
        archive_list = "; ".join(archive_details) or ", ".join(
            str(path) for path in sorted(set(sample_archives))
        )
        detail = (
            "Sample ZIPまたはIMC_Sampleフォルダーは見つかりましたが、"
            f"利用できるRaster Mode設定が見つかりませんでした。内容: {archive_list}"
            f" / フォルダー: {', '.join(str(path) for path in sample_folders)}"
        )
        raise ImcConfigurationError(detail, "imcSampleInvalid",
                                    [*sorted(set(sample_archives)), *sample_folders])
    else:
        searched = ", ".join(str(base) for base in bases)
        detail = (
            "Sample ZIPもIMC_Sampleフォルダーも見つかりませんでした。"
            f"確認した場所: {searched}"
        )
    raise ImcConfigurationError(detail, "imcSampleMissing", bases)


# Raster Mode SAPの入力、出力、解像度、フィルター、地図説明を設定する。
def configure_sap(source, output, work_dir, raster_filter,
                  source_folder=None, min_resolution=None, max_resolution=None,
                  filter_alpha=None, filter_image_boundary=None,
                  atlas_description=None):
    if os.name != "nt":
        raise RuntimeError("IMC用SAPのパス設定はWindows上で実行してください")
    source = Path(source).resolve()
    output = Path(output).resolve()
    work_dir = Path(work_dir).resolve()
    raster_filter = Path(raster_filter).resolve() if raster_filter is not None else None
    source_folder = Path(source_folder).resolve() if source_folder is not None else None
    if (min_resolution is None) != (max_resolution is None):
        raise ValueError("Min/Max Resolutionは両方指定してください")
    if min_resolution is not None and (min_resolution < 1 or max_resolution < min_resolution):
        raise ValueError("Resolutionは1以上で、MaxはMin以上にしてください")
    if filter_alpha is not None and not 0 <= filter_alpha <= 255:
        raise ValueError("Filter Alphaは0〜255で指定してください")
    if atlas_description is not None:
        if (not atlas_description or not atlas_description.isascii()
                or any(ord(char) < 32 or ord(char) > 126 for char in atlas_description)):
            raise ValueError("Atlas Descriptionは空でない半角ASCII文字で指定してください")
        if len(atlas_description) > 64:
            raise ValueError("Atlas Descriptionは64文字以内で指定してください")

    if source == output:
        raise ValueError("入力SAPを上書きできません")
    if not source.is_file():
        raise FileNotFoundError(f"入力SAPがありません: {source}")
    if output.exists():
        raise FileExistsError(f"出力SAPが既にあります: {output}")
    if work_dir.exists() and any(work_dir.iterdir()):
        raise FileExistsError(f"Work Directoryが空ではありません: {work_dir}")
    if source_folder is not None and not source_folder.is_dir():
        raise FileNotFoundError(f"Source Folderがありません: {source_folder}")
    if raster_filter is not None:
        for suffix in (".shp", ".shx", ".dbf", ".prj"):
            component = raster_filter.with_suffix(suffix)
            if not component.is_file():
                raise FileNotFoundError(f"Raster Filter shapefile一式が不足しています: {component}")

    raw = source.read_bytes()
    if not raw.startswith(MAGIC):
        raise ValueError("SAP signatureがGPB2ではありません")
    declared_length, body_start = read_varint(raw, len(MAGIC))
    body = raw[body_start:]
    if declared_length != len(body):
        raise ValueError(
            f"SAP長が一致しません: header={declared_length}, actual={len(body)}"
        )

    root_fields = parse_fields(body)
    mode = one_field(root_fields, 1, 0, "SAP")
    mode_value, mode_end = read_varint(mode[2], 0)
    if mode_end != len(mode[2]) or mode_value != 1:
        raise ValueError("このSAPはRaster Modeではありません")

    raster = one_field(root_fields, 3, 2, "SAP")[2]
    raster_fields = parse_fields(raster)
    source_field = one_field(raster_fields, 1, 2, "Raster Mode")
    if not source_field[2] and source_folder is None:
        raise ValueError("Source Folderが空です")
    work_value = normalize_imc_path(work_dir, directory=True).encode("ascii")
    raster_updated = set_length_field(
        raster, 2, work_value, "Raster Mode Work Directory"
    )
    if source_folder is not None:
        source_value = normalize_imc_path(source_folder, directory=True).encode("ascii")
        raster_updated = set_length_field(
            raster_updated, 1, source_value, "Raster Mode Source Folder"
        )
    if min_resolution is not None:
        raster_updated = replace_single_fixed32_field(
            raster_updated, 3, min_resolution, "Raster Mode Min Resolution"
        )
        raster_updated = replace_single_fixed32_field(
            raster_updated, 4, max_resolution, "Raster Mode Max Resolution"
        )
    body_updated = replace_single_length_field(
        body, 3, raster_updated, "Raster Mode"
    )

    # Sample設定によってはKeyhole Mode入力欄がありません。
        # 欄がある場合はKMLのパスを新しいRaster入力フォルダーに合わせます。
    source_name = None
    if source_folder is not None:
        root_fields = parse_fields(body_updated)
        source_refs = [f for f in root_fields if f[0] == 4 and f[1] == 2]
        if len(source_refs) > 1:
            raise ValueError("Keyhole Mode input: root field 4 が複数あります")
        if source_refs:
            source_ref = source_refs[0]
            source_ref_fields = parse_fields(source_ref[2])
            source_path = one_field(source_ref_fields, 1, 2, "Keyhole input path")
            old_path = source_path[2].decode("ascii")
            source_name = old_path.replace("\\", "/").rsplit("/", 1)[-1]
            keyhole_path = normalize_imc_path(source_folder / source_name).encode("ascii")
            source_ref_updated = replace_single_length_field(
                source_ref[2], 1, keyhole_path, "Keyhole input path"
            )
            body_updated = replace_single_length_field(
                body_updated, 4, source_ref_updated, "Keyhole Mode input"
            )

    # Sample設定ごとにRaster Optionsの構造が異なります。
    # テンプレートに項目がなくても、フィルターパスとAlpha値を設定できるようにします。
    root_fields = parse_fields(body_updated)
    options_fields = [f for f in root_fields if f[0] == 9 and f[1] == 2]
    if len(options_fields) > 1:
        raise ValueError("SAP Raster Options: root field 9 が複数あります")
    options = options_fields[0][2] if options_fields else b""
    filter_value = (
        normalize_imc_path(raster_filter).encode("ascii")
        if raster_filter is not None else b""
    )
    options_updated = set_length_field(
        options, 2, filter_value, "Raster Filter Shapefile"
    )
    if filter_alpha is not None:
        options_updated = set_varint_field(
            options_updated, 6, filter_alpha, "Raster Filter Alpha"
        )
    body_updated = set_length_field(
        body_updated, 9, options_updated, "SAP Raster Options"
    )
    if filter_image_boundary is not None:
        # ルートのfield 17はIMCのFilter Image Boundaryチェック欄（0/1）です。
        root_fields = parse_fields(body_updated)
        matches = [f for f in root_fields if f[0] == 17 and f[1] == 0]
        if len(matches) > 1:
            raise ValueError("Filter Image Boundary: root field 17 が複数あります")
        encoded = encode_varint((17 << 3) | 0) + encode_varint(int(filter_image_boundary))
        if matches:
            body_updated = replace_single_varint_field(
                body_updated, 17, int(filter_image_boundary), "Filter Image Boundary"
            )
        else:
            body_updated += encoded

    if atlas_description is not None:
        # ルートのfield 7はAtlas Options、その内側のfield 3はDescriptionです。
        root_fields = parse_fields(body_updated)
        atlas_matches = [f for f in root_fields if f[0] == 7]
        if len(atlas_matches) > 1:
            raise ValueError("Atlas Options: root field 7 が複数あります")
        if atlas_matches and atlas_matches[0][1] != 2:
            raise ValueError("Atlas Options: root field 7 のwire typeが不正です")
        atlas_options = atlas_matches[0][2] if atlas_matches else b""
        atlas_options = set_length_field(
            atlas_options, 3, atlas_description.encode("ascii"),
            "Atlas Description"
        )
        body_updated = set_length_field(body_updated, 7, atlas_options, "Atlas Options")

    result = MAGIC + encode_varint(len(body_updated)) + body_updated
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + ".tmp")
    try:
        temp.write_bytes(result)
        temp.replace(output)
    finally:
        if temp.exists():
            temp.unlink()
    print(f"入力SAP: {source}")
    print("Raster Filter:", raster_filter if raster_filter is not None else "(なし)")
    if source_folder is not None:
        print(f"Source Folder: {source_folder}")
        if source_name is not None:
            print(f"Keyhole Input: {source_folder / source_name}")
    if min_resolution is not None:
        print(f"Resolution: Min={min_resolution}, Max={max_resolution}")
    if filter_alpha is not None:
        print(f"Filter Alpha: {filter_alpha}")
    if filter_image_boundary is not None:
        print(f"Filter Image Boundary: {'ON' if filter_image_boundary else 'OFF'}")
    if atlas_description is not None:
        print(f"Atlas Description: {atlas_description}")
    print(f"Work Directory: {work_dir}")
    print(f"出力SAP: {output}")


# 引数を検証し、指定条件のRaster Mode SAPを生成する。
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sap", type=Path, help="元のRaster Mode SAP（変更しません）")
    filter_group = parser.add_mutually_exclusive_group(required=True)
    filter_group.add_argument("--raster-filter", type=Path,
                              help="Raster Filter Shapefile（.shp）")
    filter_group.add_argument("--no-raster-filter", action="store_true",
                              help="Raster Filterを空にして対照用SAPを生成")
    parser.add_argument("--work-dir", required=True, type=Path,
                        help="空または未作成の新規Work Directory")
    parser.add_argument("--source-folder", type=Path,
                        help="Raster ModeのSource Folderを変更")
    parser.add_argument("--min-resolution", type=float,
                        help="Raster ModeのMin Resolution（Maxと同時指定）")
    parser.add_argument("--max-resolution", type=float,
                        help="Raster ModeのMax Resolution（Minと同時指定）")
    parser.add_argument("--filter-alpha", type=int,
                        help="Raster OptionsのFilter Alpha（0〜255）")
    parser.add_argument("--atlas-description",
                        help="Atlas OptionsのDescription（例: M=Map01）")
    boundary = parser.add_mutually_exclusive_group()
    boundary.add_argument("--filter-image-boundary", dest="filter_image_boundary",
                          action="store_true", help="黒い画像境界をフィルター")
    boundary.add_argument("--no-filter-image-boundary", dest="filter_image_boundary",
                          action="store_false", help="画像境界フィルターを無効化")
    parser.set_defaults(filter_image_boundary=None)
    parser.add_argument("--out", required=True, type=Path,
                        help="新しいSAPの出力パス")
    args = parser.parse_args(argv)
    raster_filter = None if args.no_raster_filter else args.raster_filter
    configure_sap(
        args.sap, args.out, args.work_dir, raster_filter,
        args.source_folder, args.min_resolution, args.max_resolution,
        args.filter_alpha, args.filter_image_boundary, args.atlas_description
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        print("エラー:", exc, file=sys.stderr)
        sys.exit(1)
