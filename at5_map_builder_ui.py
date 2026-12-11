#!/usr/bin/env python3
"""範囲を選び、AT5地図の作成を実行するローカルブラウザー画面。

Python標準ライブラリーで動作し、背景地図の表示にはブラウザーの通信を使う。
"""
from __future__ import annotations

import ctypes
import json
import locale
import os
import subprocess
import sys
import threading
import tempfile
import io
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from configure_imc_raster_sap import find_raster_template
from version_check import VersionCheck

ROOT = Path(__file__).resolve().parent
BUILDER = ROOT / "build_at5_map.py"
DEFAULT_BBOX = [35.140, 139.130, 35.330, 139.590]
US_DEFAULT_BBOX = [38.900, -77.150, 39.100, -76.850]
CA_DEFAULT_BBOX = [50.214233, -96.158783, 50.423633, -95.727683]
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AT5MapBuilder"
STATE_FILE = STATE_DIR / "range-ui-state.json"
DEFAULT_COPY_TO = ""
DEFAULT_IMC_EXE = os.environ.get("AT5_IMC_EXE", "")
DEFAULT_BASE_MAP = "standard"
DEFAULT_ZOOM = 15
DEFAULT_LAKE_CONTOURS = False
# 画面表示の版番号をVERSIONファイルで一元管理する。
TOOL_VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()


# 初回起動時だけ使うWindowsの地域と言語設定を取得する。
def windows_country_code():
    if os.name != "nt":
        current_locale = locale.getlocale()[0] or ""
        return current_locale.split("_")[-1].upper() if "_" in current_locale else ""
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        get_geo_name = kernel32.GetUserDefaultGeoName
        get_geo_name.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
        get_geo_name.restype = ctypes.c_int
        buffer = ctypes.create_unicode_buffer(16)
        if get_geo_name(buffer, len(buffer)):
            return buffer.value.upper()
    except (AttributeError, OSError):
        pass
    return ""


def windows_default_language():
    if os.name != "nt":
        return "ja" if (locale.getlocale()[0] or "").lower().startswith("ja") else "en"
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        get_ui_language = kernel32.GetUserDefaultUILanguage
        get_ui_language.restype = ctypes.c_ushort
        primary_language = get_ui_language() & 0x03FF
        return "ja" if primary_language == 0x11 else "en"
    except (AttributeError, OSError):
        return "en"


def initial_region_defaults():
    country = windows_country_code()
    if country == "JP":
        return DEFAULT_BBOX, "standard"
    if country == "CA":
        return CA_DEFAULT_BBOX, "cbmt"
    # その他の地域はUSGSと米国内の初期範囲を使う。
    return US_DEFAULT_BBOX, "usgs_imagery"


DEFAULT_LANGUAGE = windows_default_language()

HTML = r"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lowrance魚群探知機用 AT5地図作成ツール</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
*{box-sizing:border-box} body{margin:0;font:15px system-ui,sans-serif;color:#18212b}
header{padding:10px 16px;background:#173c58;color:white;display:flex;justify-content:space-between;align-items:center;gap:16px} h1{font-size:19px;margin:0} .version{font-size:13px;color:#d8e7f1;white-space:nowrap}.version-notice{font-size:12px;color:#d8e7f1;font-weight:400;white-space:nowrap}.header-tools{display:flex;align-items:center;gap:12px}.header-tools label{display:inline;margin:0;color:white;font-size:13px}.header-tools select{width:auto;padding:4px 8px;font-size:13px}
main{display:grid;grid-template-columns:minmax(330px,390px) 1fr;min-height:calc(100vh - 48px)}
aside{padding:14px;border-right:1px solid #ccd4da;overflow:auto}
#map{height:calc(100vh - 48px);min-height:520px}
label{display:block;font-weight:600;margin:11px 0 4px}
input,textarea,button,select{font:inherit;padding:8px;border:1px solid #aab6bf;border-radius:5px;width:100%}
input[type=checkbox]{width:auto;vertical-align:middle;margin-right:6px}
textarea{height:62px;resize:vertical} button{cursor:pointer;background:#eef4f7} button:disabled{opacity:.55;cursor:not-allowed;background:#a9b4bb;color:#f7fafb;border-color:#a9b4bb}
.map-option{margin:8px 0}.map-option label{margin-top:8px}.map-option .note{margin:4px 0}
.path-picker{display:flex;gap:6px}.path-picker input{flex:1;min-width:0}.path-picker button{width:auto;white-space:nowrap}
.actions{display:flex;gap:8px;margin-top:8px}.actions button{flex:1}
.primary{background:#176b9b;color:white;border-color:#176b9b}
.good{background:#e8f6ec;color:#175b2b}
.warning{background:#fff0d9;color:#754500}
.note{font-size:13px;color:#52606b;line-height:1.45}
.coordinate-readout{margin:6px 0 2px;padding:7px 9px;background:#f4f6f8;border-radius:5px}
.coordinate-heading{display:flex;align-items:center;justify-content:space-between;gap:6px}.coordinate-heading select{width:auto;padding:2px 5px;font-size:12px;flex-shrink:0}
.coordinate-readout strong{color:#263746}.coordinate-readout details{margin-top:4px}
.coordinate-readout summary{cursor:pointer}.coordinate-corners{margin:4px 0 0;padding-left:20px}
dialog{border:1px solid #aab6bf;border-radius:8px;width:min(480px,calc(100vw - 32px));padding:18px;box-shadow:0 12px 32px #0003}dialog::backdrop{background:#0006}dialog h2{margin:0 0 8px;font-size:19px}dialog .actions{margin-top:12px}
#status.error{background:#fde8e8;color:#8b2020;border:1px solid #dc9b9b}
#status{white-space:pre-wrap;background:#f4f6f8;padding:9px;min-height:42px;margin-top:10px}
@media(max-width:800px){main{display:flex;flex-direction:column}aside{border:0}#map{height:55vh;min-height:380px}}
</style>
</head>
<body>
<header><h1 data-i18n="title">Lowrance魚群探知機用 AT5地図作成ツール</h1><div class="header-tools"><label for="language" data-i18n="languageLabel">Language</label><select id="language" aria-label="Language"><option value="en">English</option><option value="ja">日本語</option></select><span class="version">v__TOOL_VERSION__</span><span id="versionNotice" class="version-notice" hidden></span></div></header>
<main>
<aside>
<p class="note" data-i18n="mapInstructions">地図は通常ドラッグで移動できます。「範囲選択」をONにした間だけドラッグで範囲を囲めます。座標は「南 西 北 東」の順で入力します。最後に使った範囲は次回も保持されます。</p>
<button id="selectMode" data-i18n="selectOff">範囲選択: OFF（ドラッグで地図移動）</button>
<div class="map-option">
<label for="baseMap" data-i18n="baseMapLabel">背景地図</label>
<select id="baseMap">
<option value="standard" data-i18n="mapStandard">JP: 国土地理院 / 標準地図</option>
<option value="aerial" data-i18n="mapAerial">JP: 国土地理院 / 航空写真</option>
<option value="cbmt" data-i18n="mapCbmt">CA: NRCan / 標準地図</option>
<option value="ca_satellite" data-i18n="mapCaSatellite">CA: EOX / 衛星画像（2016年）</option>
<option value="usgs_topo" data-i18n="mapUsgsTopo">US: USGS / 地形図</option>
<option value="usgs_imagery" data-i18n="mapUsgs">US: USGS / 航空写真</option>
</select>
<label id="lakeContoursLabel" data-i18n-title="lakeContoursTip" title="オンにすると、国土地理院の湖沼図に収録されている湖の等深線が作成する地図に含まれます。湖沼図の等深線は背景地図に焼き込まれるため、魚探上で湖沼図の等深線だけを個別に表示・非表示にはできません。海や未調査の湖沼の等深線は含まれません。"><input id="lakeContours" type="checkbox"><span data-i18n="lakeContours">湖沼図（湖の等深線）を重ねる</span></label>
<label for="mapZoom" data-i18n="zoomLabel">出力ズームレベル</label>
<select id="mapZoom" data-i18n-title="zoomTip" title="ZLを1段上げると、地図の細かさ（地上解像度）は約2倍になります。同じ範囲で必要なタイル数・画像データ量は約4倍が目安です。完成容量は写真の内容や圧縮率で変わります。ブラウザーの表示倍率は変わりません。">
<option value="15">ZL 15</option>
<option value="16">ZL 16</option>
<option value="17">ZL 17</option>
</select>
<p class="note" data-i18n="mapAvailability">湖沼図は国土地理院が公開する調査済み湖沼の範囲で利用できます。航空写真・湖沼図の取得範囲は地図上で確認してください。</p>
</div>
<label for="bbox" data-i18n="bboxLabel">範囲（南, 西, 北, 東）</label>
<textarea id="bbox" spellcheck="false" placeholder="35.140, 139.130, 35.330, 139.590" data-i18n-title="bboxTip" title="南, 西, 北, 東の順に入力し、Enterで地図上の選択範囲へ反映します。"></textarea>
<div id="coordinateReadout" class="coordinate-readout note" aria-live="polite">
<div class="coordinate-heading"><strong data-i18n="centerCoordinateLabel">魚探で確認する中心座標</strong><select id="coordinateFormat" aria-label="Coordinate format" data-i18n-title="coordinateFormatTip"><option value="DDM">DDM</option><option value="DMS">DMS</option></select></div>
<div id="centerCoordinate"></div>
<details><summary data-i18n="cornerCoordinatesLabel">四隅の座標を表示</summary><ul class="coordinate-corners">
<li><span data-i18n="southwestLabel">南西</span>: <span id="southwestCoordinate"></span></li>
<li><span data-i18n="southeastLabel">南東</span>: <span id="southeastCoordinate"></span></li>
<li><span data-i18n="northwestLabel">北西</span>: <span id="northwestCoordinate"></span></li>
<li><span data-i18n="northeastLabel">北東</span>: <span id="northeastCoordinate"></span></li>
</ul></details>
</div>
<div id="estimate" class="note"></div>
<label for="mapName" data-i18n="mapNameLabel">Ti2で選ぶ地図名／AT5先頭文字（任意）</label>
<input id="mapName" placeholder="例: Map01" data-i18n-placeholder="mapNamePlaceholder" maxlength="32">
<label for="copyTo" data-i18n="outputLabel">出力先フォルダー</label>
<div class="path-picker"><input id="copyTo" placeholder="例: F:\ShadedRelief" data-i18n-placeholder="outputPlaceholder" data-i18n-title="outputTip" title="SDカードに保存する場合は、カード直下の ShadedRelief フォルダーを指定してください。例：F:\ShadedRelief。PCに保存する場合は任意のフォルダーを指定できます。"><button id="browseOutput" type="button" data-i18n="browse">参照…</button></div>
<div class="actions"><button id="imcSettings" type="button" data-i18n="imcSettings">IMC設定</button><span id="imcStatus" class="note" data-i18n="checking">確認中…</span></div>
<dialog id="imcDialog">
<h2 data-i18n="imcDialogTitle">IMCの場所を設定</h2>
<p class="note" data-i18n="imcHelp">「参照…」からInsightMapCreator.exeを選ぶか、エクスプローラーでコピーしたパスを貼り付けてください。Raster Mode設定はmapcreator.zip内のSample ZIPから自動取得するため、追加展開は不要です。設定はこのPCに保存され、「IMC設定」からいつでも変更できます。</p>
<label for="imcPath" data-i18n="imcPathLabel">InsightMapCreator.exeのパス</label>
<div class="path-picker"><input id="imcPath" placeholder="例: C:\Users\名前\Documents\AT5MapBuilder\IMC\InsightMapCreator.exe" data-i18n-placeholder="imcPathPlaceholder"><button id="browseImc" type="button" data-i18n="browse">参照…</button></div>
<p id="imcPathError" class="note warning"></p>
<div class="actions"><button id="cancelImc" type="button" data-i18n="cancel">キャンセル</button><button id="saveImc" type="button" class="primary" data-i18n="save">保存</button></div>
</dialog>


<p class="note" data-i18n="buildNotes">生成条件：Min 1〜Max 8192 / Filter Alpha 0。容量1,000 MB・タイル数1,000枚は目安です。超えても警告のみで作成を続けます。名前を入力すると、AT5ファイル名の先頭と魚探の地図名に使われます。</p>
<details class="note"><summary data-i18n="legalSummary">出典・安全上の注意</summary><p data-i18n="legalBody">生成地図は正式な航海用海図ではありません。利用前に出典・地域ごとの利用条件と、機器上での表示を確認してください。ビルドで使った出典と注意事項はAT5と一緒に保存されます。</p></details>
<label for="command" data-i18n="commandLabel">PowerShellコマンド（編集できます）</label>
<textarea id="command" rows="4" spellcheck="false"></textarea>
<button id="runPowerShell" class="primary" data-i18n="runPowerShell">PowerShellで実行</button>
<div id="status" data-i18n="starting">起動しています…</div>
<p class="note" data-i18n="windowsOnly">本ツールはWindows専用です。実行状況と詳細はPowerShellで確認できます。</p>
</aside>
<div id="map"></div>
</main>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
// 範囲入力と地図描画の連携を行うクライアント側処理。
// 翻訳を言語ごとに集約し、対応言語を増やす場合はここへ辞書を追加する。
const messages={
 ja:{title:'Lowrance魚群探知機用 AT5地図作成ツール',languageLabel:'Language',mapInstructions:'地図は通常ドラッグで移動できます。「範囲選択」をONにした間だけドラッグで範囲を囲めます。座標は「南 西 北 東」の順で入力します。最後に使った範囲は次回も保持されます。',selectOff:'範囲選択: OFF（ドラッグで地図移動）',selectOn:'範囲選択: ON（ドラッグで範囲指定）',baseMapLabel:'背景地図',mapStandard:'JP: 国土地理院 / 標準地図',mapAerial:'JP: 国土地理院 / 航空写真',mapCbmt:'CA: NRCan / 標準地図',mapCaSatellite:'CA: EOX / 衛星画像（2016年）',caAvailability:'カナダの等深線はマニトバ州の調査済み湖沼のみ。未提供の水域は水深不明です。衛星画像は2016年・約10m解像度（ZL15以上は拡大のみ）です。',caAreaReset:'カナダの初期範囲へ移動しました。',caCoordinateMismatch:'カナダ周辺の範囲を指定してください。',mapUsgsTopo:'US: USGS / 地形図',mapUsgs:'US: USGS / 航空写真',lakeContours:'湖沼図（湖の等深線）を重ねる',lakeContoursTip:'このチェックボックスを入れると、湖沼図の等深線が作成する地図に含まれます。魚探上で湖沼図の等深線だけを個別に表示・非表示にはできません。海や未調査の湖沼の等深線は含まれません。カナダの地図ではマニトバ州が公開する調査済み湖沼の等深線を使用します。',zoomLabel:'出力ズームレベル',zoomTip:'ZLを1段上げると、地図の細かさ（地上解像度）は約2倍になります。同じ範囲で必要なタイル数・画像データ量は約4倍が目安です。完成容量は写真の内容や圧縮率で変わります。ブラウザーの表示倍率は変わりません。',mapAvailability:'湖沼図は国土地理院が公開する調査済み湖沼の範囲で利用できます。航空写真・湖沼図の取得範囲は地図上で確認してください。',bboxLabel:'範囲（南, 西, 北, 東）',bboxTip:'南, 西, 北, 東の順に入力し、Enterで地図上の選択範囲へ反映します。',mapNameLabel:'魚探で選ぶ地図名／AT5先頭文字（任意）',outputLabel:'出力先フォルダー',outputTip:'SDカードに保存する場合は、カード直下の ShadedRelief フォルダーを指定してください。PCに保存する場合は任意のフォルダーを指定できます。',browse:'参照…',imcSettings:'IMC設定',checking:'確認中…',imcDialogTitle:'IMCの場所を設定',imcHelp:'「参照…」からInsightMapCreator.exeを選ぶか、エクスプローラーでコピーしたパスを貼り付けてください。Raster Mode設定はmapcreator.zip内のSample ZIPから自動取得します。設定はこのPCに保存され、「IMC設定」からいつでも変更できます。',imcPathLabel:'InsightMapCreator.exeのパス',cancel:'キャンセル',save:'保存',buildNotes:'生成条件：Min 1〜Max 8192 / Filter Alpha 0。容量1,000 MB・タイル数1,000枚は目安です。超えても警告のみで作成を続けます。名前を入力すると、AT5ファイル名の先頭と魚探の地図名に使われます。',legalSummary:'出典・安全上の注意',legalBody:'生成地図は正式な航海用海図ではありません。利用前に出典・地域ごとの利用条件と、機器上での表示を確認してください。ビルドで使った出典と注意事項はAT5と一緒に保存されます。',commandLabel:'PowerShellコマンド（編集できます）',runPowerShell:'PowerShellで実行',starting:'起動しています…',windowsOnly:'本ツールはWindows専用です。画面表示は日本語・英語を選べます。ビルドスクリプトのターミナル出力は日本語です。',rangeInvalid:'範囲の数値が不正です。南 西 北 東の順に入力してください。',rangeUpdated:'範囲を更新しました。',estimate:(a,z,m,b,w)=>`範囲面積 約${a} km² / ZL${z}のAT5概算 約${m} MiB（${b} MB）。目安は1,000 MB以内。実サイズは地図の内容や圧縮率で変わります。${w?' 米国本土以外を含む範囲です。USGSの地図タイルは地域・ズームにより内容や提供状況が異なり、取得できない場合があります。':''}`,zoomUsgsTip:' USGS航空写真はZL16までです。ZL17のタイルを取得できない地域があるため選択できません。',outsideUsWarning:'米国本土以外を含む範囲です。USGSの地図タイルは地域・ズームにより内容や提供状況が異なり、取得できない場合があります。',imcValid:'IMC設定済み',imcMissing:'IMC設定を確認してください',imcUnset:'IMC未設定',rangeLoaded:'範囲を読み込みました。地図はドラッグで移動できます。',usgsAreaReset:'保存範囲がUSGS地図の表示位置と合わないため、米国内の初期範囲へ移動しました。',usgsCoordinateMismatch:'選択範囲の座標が米国の範囲外です。USGS地図の表示位置を確認してください。',gsiAreaReset:'保存範囲が国土地理院地図の表示範囲外だったため、日本の初期範囲へ移動しました。',gsiCoordinateMismatch:'選択範囲が国土地理院タイルの日本付近の範囲外です。地図上の範囲を確認してください。',defaultRange:'既定の範囲を表示しています。',bboxError:'先に正しい範囲を指定してください。',outputMissing:'出力先パスを入力してください。',nameError:'AT5名の先頭文字は半角英数字とハイフンで入力してください。',commandError:'PowerShellコマンドを確認してください。',buildRunning:'Buildを実行中です。詳細はPowerShellで確認できます。',buildDone:'Buildが完了しました。PowerShellで結果を確認できます。',buildFailed:'Buildに失敗しました。PowerShellで詳細を確認してください。',buildEnded:'処理が終了しました。ログを確認してください。',imcPathRequired:'InsightMapCreator.exeのパスを入力してください。',imcChecking:'IMCと付属設定を確認しています…',imcSaved:'IMCの場所を保存しました。',rangeBad:'bboxは南・西・北・東の4数値で指定してください。'},
 en:{title:'AT5 Map Builder for Lowrance Fish Finders',languageLabel:'Language',mapInstructions:'Drag the map to move it. Turn on “Select area” to draw a map area by dragging. Enter coordinates in south, west, north, east order. The last area is restored next time.',selectOff:'Select area: OFF (drag to move map)',selectOn:'Select area: ON (drag to select area)',baseMapLabel:'Base map',mapStandard:'JP: GSI / Standard map',mapAerial:'JP: GSI / Aerial imagery',mapCbmt:'CA: NRCan / Standard map',mapCaSatellite:'CA: EOX / Satellite imagery (2016)',caAvailability:'Depth contours: surveyed lakes in Manitoba only. Missing contours mean unknown depth. Satellite imagery: 2016, about 10 m resolution (ZL15+ is upscaled).',caAreaReset:'Moved to the default Canadian area.',caCoordinateMismatch:'Select an area around Canada.',mapUsgsTopo:'US: USGS / Topographic map',mapUsgs:'US: USGS / Aerial imagery',lakeContours:'Overlay lake depth contours',lakeContoursTip:'When checked, lake depth contours from GSI (Japan) or surveyed Manitoba lakes (Canada) are included in the generated map. They are baked into the map and cannot be toggled independently on the fish finder. Sea contours and unsurveyed lakes are not included. USGS maps do not support this overlay.',zoomLabel:'Output zoom level',zoomTip:'Increasing ZL by one doubles ground detail (resolution). For the same area, tile count and image data are roughly four times larger. Final size depends on image content and compression. This does not change the browser zoom.',mapAvailability:'GSI lake maps are available only for surveyed lakes published by GSI. Check the map to see aerial imagery and lake-map coverage.',bboxLabel:'Area (south, west, north, east)',bboxTip:'Enter coordinates in south, west, north, east order. Press Enter to update the selected map area.',mapNameLabel:'Map name shown on the fish finder / AT5 filename prefix (optional)',outputLabel:'Output folder',outputTip:'For an SD card, select the ShadedRelief folder at the card root. You can choose any folder on your PC.',browse:'Browse...',imcSettings:'IMC settings',checking:'Checking...',imcDialogTitle:'Set IMC location',imcHelp:'Select InsightMapCreator.exe with Browse... or paste its path from File Explorer. Raster Mode settings are found automatically in the Sample ZIP inside mapcreator.zip. The setting is saved on this PC and can be changed here at any time.',imcPathLabel:'InsightMapCreator.exe path',cancel:'Cancel',save:'Save',buildNotes:'Build settings: Min 1 to Max 8192 / Filter Alpha 0. The 1,000 MB and 1,000 tile figures are guidelines; exceeding them shows a warning but does not stop the build. The name is used as the AT5 filename prefix and map name shown on the fish finder.',legalSummary:'Sources and safety',legalBody:'Generated maps are not official navigational charts. Check source credits, local terms, and the map display on your device before use. A source and safety notice is saved alongside the AT5 files.',commandLabel:'PowerShell command (editable)',runPowerShell:'Run in PowerShell',starting:'Starting...',windowsOnly:'This tool runs on Windows only. The UI is available in Japanese and English. Build script output in the terminal remains Japanese.',rangeInvalid:'Invalid area coordinates. Enter south, west, north, east.',rangeUpdated:'Area updated.',estimate:(a,z,m,b,w)=>`Area: about ${a} km² / Estimated AT5 size at ZL${z}: about ${m} MiB (${b} MB). Aim for 1,000 MB or less. Actual size varies with map content and compression.${w?' This area extends beyond the contiguous United States. USGS tile coverage and detail vary by region and zoom level, and some tiles may be unavailable.':''}`,zoomUsgsTip:' USGS imagery supports up to ZL16. ZL17 is unavailable because tiles may not exist in some areas.',outsideUsWarning:'This area extends beyond the contiguous United States. USGS tile coverage and detail vary by region and zoom level, and some tiles may be unavailable.',imcValid:'IMC configured',imcMissing:'Check IMC settings',imcUnset:'IMC not configured',rangeLoaded:'Area loaded. Drag the map to move it.',usgsAreaReset:'The saved area did not match the USGS map view. Moved to the default U.S. area.',usgsCoordinateMismatch:'The selected coordinates are outside the U.S. area. Check the USGS map position.',gsiAreaReset:'The saved area is outside GSI coverage. Moved to the default Japan area.',gsiCoordinateMismatch:'The selected coordinates are outside the Japan area covered by GSI tiles. Check the selected area.',defaultRange:'Showing the default area.',bboxError:'Enter a valid area first.',outputMissing:'Enter an output folder.',nameError:'Use ASCII letters, numbers, and hyphens for the AT5 name prefix.',commandError:'Check the PowerShell command.',buildRunning:'Build is running. See PowerShell for details.',buildDone:'Build completed. Check the result in PowerShell.',buildFailed:'Build failed. See PowerShell for details.',buildEnded:'Process ended. Check the log.',imcPathRequired:'Enter the path to InsightMapCreator.exe.',imcChecking:'Checking IMC and its settings...',imcSaved:'IMC location saved.',rangeBad:'Enter four numeric coordinates in south, west, north, east order.'}
};
Object.assign(messages.ja,{folderPickerError:'フォルダー選択画面を開けません',filePickerError:'ファイル選択画面を開けません',outputSaved:'出力先フォルダーを設定しました。',imcSetError:'IMCを設定できません',powershellError:'PowerShellを起動できません',mapNamePlaceholder:'例: Map01',outputPlaceholder:'例: F:\\ShadedRelief',imcPathPlaceholder:'例: C:\\Users\\Name\\Documents\\AT5MapBuilder\\IMC\\InsightMapCreator.exe'});
Object.assign(messages.en,{folderPickerError:'Could not open the folder picker.',filePickerError:'Could not open the file picker.',outputSaved:'Output folder set.',imcSetError:'Could not configure IMC.',powershellError:'Could not start PowerShell.',mapNamePlaceholder:'Example: Map01',outputPlaceholder:'Example: F:\\ShadedRelief',imcPathPlaceholder:'Example: C:\\Users\\Name\\Documents\\AT5MapBuilder\\IMC\\InsightMapCreator.exe'});
Object.assign(messages.ja,{centerCoordinateLabel:'魚探で確認する中心座標',coordinateFormatTip:'座標形式：DDM（度・小数分）／DMS（度・分・秒）',cornerCoordinatesLabel:'四隅の座標を表示',southwestLabel:'南西',southeastLabel:'南東',northwestLabel:'北西',northeastLabel:'北東'});
Object.assign(messages.en,{centerCoordinateLabel:'Center coordinates to check on the fish finder',coordinateFormatTip:'Coordinate format: DDM (degrees and decimal minutes) / DMS (degrees, minutes and seconds)',cornerCoordinatesLabel:'Show corner coordinates',southwestLabel:'Southwest',southeastLabel:'Southeast',northwestLabel:'Northwest',northeastLabel:'Northeast'});
let language=__DEFAULT_LANGUAGE_JSON__;
let newerVersion=null;
function renderVersionNotice(){
 const el=document.getElementById('versionNotice');
 el.hidden=!newerVersion;
 el.textContent=newerVersion?(language==='ja'?'新版 v':'New version v')+newerVersion:'';
}
// 本体初期化とは独立した任意の確認。失敗時は何も表示しない。
async function checkVersion(){
 try{
  const response=await fetch('/version-check',{cache:'no-store'});
  if(!response.ok)return;
  const result=await response.json();
  if(typeof result.newer==='string'&&/^\d{1,9}\.\d{1,9}\.\d{1,9}$/.test(result.newer)){
   newerVersion=result.newer;renderVersionNotice();
  }
 }catch(e){}
}
const languageBox=document.getElementById('language');
const coordinateFormatBox=document.getElementById('coordinateFormat');
function t(key,...args){const value=messages[language]?.[key]??messages.en[key]??key;return typeof value==='function'?value(...args):value}
function applyLanguage(){renderVersionNotice();document.documentElement.lang=language;document.title=t('title');document.querySelectorAll('[data-i18n]').forEach(el=>el.textContent=t(el.dataset.i18n));document.querySelectorAll('[data-i18n-title]').forEach(el=>el.title=t(el.dataset.i18nTitle));document.querySelectorAll('[data-i18n-placeholder]').forEach(el=>el.placeholder=t(el.dataset.i18nPlaceholder));languageBox.value=language;coordinateFormatBox.setAttribute('aria-label',t('coordinateFormatTip'));refreshMapLayers();updateCoordinateReadout();updateEstimate();}
const pythonExecutable = __PYTHON_EXECUTABLE_JSON__;
const toolRoot = __TOOL_ROOT_JSON__;
const commandBox = document.getElementById('command');
const map=L.map('map');
const US_DEFAULT_BBOX=[38.900,-77.150,39.100,-76.850];
const CA_DEFAULT_BBOX=[50.214233,-96.158783,50.423633,-95.727683];
function isGsiSource(s){return s==='standard'||s==='aerial'}
function isCaSource(s){return s==='cbmt'||s==='ca_satellite'}
function supportsContours(s){return isGsiSource(s)||isCaSource(s)}
function isPlausibleCaArea(a){return a[0]>=41&&a[2]<=84&&a[1]>=-141.5&&a[3]<=-52}
const baseMapBox=document.getElementById('baseMap');
const lakeContoursBox=document.getElementById('lakeContours');
const mapZoomBox=document.getElementById('mapZoom');
let baseTileLayer=null, aerialTileLayer=null, lakeContourLayer=null;
function refreshMapLayers(){
 if(baseTileLayer)map.removeLayer(baseTileLayer);
 if(aerialTileLayer)map.removeLayer(aerialTileLayer);
 if(lakeContourLayer)map.removeLayer(lakeContourLayer);
 const selected=baseMapBox.value;
 lakeContoursBox.disabled=!supportsContours(selected);
 const availability=document.querySelector('[data-i18n="mapAvailability"],[data-i18n="caAvailability"]');
 availability.dataset.i18n=isCaSource(selected)?'caAvailability':'mapAvailability';availability.textContent=t(availability.dataset.i18n);
 if(lakeContoursBox.disabled)lakeContoursBox.checked=false;
 const zoom17Option=mapZoomBox.querySelector('option[value="17"]');
 if(zoom17Option)zoom17Option.disabled=selected==='usgs_imagery';
 if(selected==='usgs_imagery'&&mapZoomBox.value==='17')mapZoomBox.value='16';
 mapZoomBox.title=t('zoomTip')+(selected==='usgs_imagery'?t('zoomUsgsTip'):'');
 if(selected==='usgs_imagery'){
  // USGSキャッシュはArcGISの行・列順で指定し、画像のネイティブ詳細はZL16まで表示する。
  baseTileLayer=L.tileLayer('https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}',{
   minZoom:0,maxZoom:18,maxNativeZoom:16,noWrap:true,
   bounds:[[24,-125],[50,-66]],
   attribution:'USDA, USGS The National Map: Orthoimagery'
  }).addTo(map);
 }else if(selected==='ca_satellite'){
  baseTileLayer=L.tileLayer.wms('https://tiles.maps.eox.at/wms',{layers:'s2cloudless_3857',version:'1.1.1',format:'image/jpeg',transparent:false,minZoom:0,maxZoom:18,maxNativeZoom:14,noWrap:true,attribution:'EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016)'}).addTo(map);
 }else if(selected==='cbmt'){
  baseTileLayer=L.tileLayer.wms('https://maps.geogratis.gc.ca/wms/CBMT',{layers:'CBMT',version:'1.1.1',format:'image/png',transparent:false,minZoom:0,maxZoom:18,noWrap:true,attribution:'Natural Resources Canada | Contains information licensed under the Open Government Licence – Canada.'}).addTo(map);
 }else if(selected==='usgs_topo'){
  // USGS TopoもArcGISの行・列順で取得する。公式キャッシュはZL23まで定義されている。
  baseTileLayer=L.tileLayer('https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}',{
   minZoom:0,maxZoom:18,maxNativeZoom:18,noWrap:true,
   bounds:[[18,-180],[72,-60]],
   attribution:'USGS The National Map: National Boundaries Dataset, 3DEP Elevation Program, Geographic Names Information System, National Hydrography Dataset, National Land Cover Database, National Structures Dataset, and National Transportation Dataset; USGS Global Ecosystems; U.S. Census Bureau TIGER/Line data; USFS Road data; Natural Earth Data; U.S. Department of State HIU; NOAA National Centers for Environmental Information.'
  }).addTo(map);
 }else{
  const standardUrl='https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png';
  baseTileLayer=L.tileLayer(standardUrl,{minZoom:5,maxZoom:18,
   attribution:'地理院タイル（標準地図） | 国土地理院'}).addTo(map);
  if(selected==='aerial'){
   aerialTileLayer=L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg',{
    minZoom:14,maxZoom:18,
    attribution:'地理院タイル（全国最新写真・シームレス） | 国土地理院'
   }).addTo(map);
  }
 }
 if(lakeContoursBox.checked&&isCaSource(selected)){
  lakeContourLayer=L.tileLayer('/manitoba-contours/{z}/{x}/{y}.png',{
   minZoom:11,maxZoom:17,noWrap:true,bounds:[[49,-102],[60,-88]],
   attribution:'Contains information from the Government of Manitoba, licensed under the OpenMB Information and Data Use License (Manitoba.ca/OpenMB)'
  }).addTo(map);
 }else if(lakeContoursBox.checked){
  lakeContourLayer=L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/lake1/{z}/{x}/{y}.png',{
   minZoom:11,maxZoom:17,opacity:0.9,
   attribution:'地理院タイル（湖沼図） | 国土地理院'
  }).addTo(map);
 }
 if(lakeContoursBox.checked&&map.getZoom()>17)map.setZoom(17);
}
let rect=null, dragStart=null, dragEnd=null, bbox=null, running=false, selectMode=false;
const box=document.getElementById('bbox'), copyTo=document.getElementById('copyTo'), mapName=document.getElementById('mapName');
const imcDialog=document.getElementById('imcDialog'), imcPath=document.getElementById('imcPath');
const imcStatus=document.getElementById('imcStatus'), imcPathError=document.getElementById('imcPathError');
let imcExePath='', imcTemplatePath='';
imcPath.addEventListener('paste',e=>{
 const pasted=e.clipboardData?.getData('text/plain');
 if(!pasted)return;
 const trimmed=pasted.trim();
 const clean=trimmed.length>=2&&trimmed.startsWith('"')&&trimmed.endsWith('"')?trimmed.slice(1,-1):pasted;
 if(clean!==pasted){e.preventDefault();const start=imcPath.selectionStart,end=imcPath.selectionEnd;imcPath.setRangeText(clean,start,end,'end');imcPath.dispatchEvent(new Event('input',{bubbles:true}))}
});

// 緯度経度の順序と大小関係を画面側で先に確認する。
function valid(a){return a.length===4&&a.every(Number.isFinite)&&a[0]<a[2]&&a[1]<a[3]&&a[0]>=-90&&a[2]<=90&&a[1]>=-180&&a[3]<=180}
// 魚探向けにDDM（小数分3桁）またはDMS（小数秒1桁）に変換する。
function fishfinderCoordinate(value,positive,negative,degreeWidth,format='DDM'){
 const hemisphere=value<0?negative:positive,absolute=Math.abs(value);
 if(format==='DMS'){
  const tenths=Math.round(absolute*36000);
  const degrees=Math.floor(tenths/36000),minutes=Math.floor(tenths%36000/600),seconds=(tenths%600)/10;
  return `${hemisphere} ${String(degrees).padStart(degreeWidth,'0')}°${String(minutes).padStart(2,'0')}′${seconds.toFixed(1).padStart(4,'0')}″`;
 }
 let degrees=Math.floor(absolute),minutes=Number(((absolute-degrees)*60).toFixed(3));
 if(minutes>=60){degrees+=1;minutes=0}
 return `${hemisphere} ${String(degrees).padStart(degreeWidth,'0')}°${minutes.toFixed(3)}′`;
}
function updateCoordinateReadout(){
 if(!bbox)return;
 const format=coordinateFormatBox.value;
 const point=(lat,lon)=>`${fishfinderCoordinate(lat,'N','S',2,format)} / ${fishfinderCoordinate(lon,'E','W',3,format)}`;
 document.getElementById('centerCoordinate').textContent=point((bbox[0]+bbox[2])/2,(bbox[1]+bbox[3])/2);
 document.getElementById('southwestCoordinate').textContent=point(bbox[0],bbox[1]);
 document.getElementById('southeastCoordinate').textContent=point(bbox[0],bbox[3]);
 document.getElementById('northwestCoordinate').textContent=point(bbox[2],bbox[1]);
 document.getElementById('northeastCoordinate').textContent=point(bbox[2],bbox[3]);
}
// 座標欄、赤い矩形、概算値、コマンドを同じ範囲に揃える。
function setBox(a,save=true,fitMap=false){
 if(!valid(a)){status(t('rangeInvalid'));return}
 bbox=a.map(Number); box.value=bbox.map(x=>x.toFixed(6)).join(', ');
 status(t('rangeUpdated'));
 const bounds=[[bbox[0],bbox[1]],[bbox[2],bbox[3]]];
 if(rect)rect.setBounds(bounds);else rect=L.rectangle(bounds,{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map);
 if(fitMap)map.fitBounds(bounds,{padding:[12,12]}); updateCoordinateReadout(); updateCommand(); updateEstimate();
 if(save) persist();
}
function parseBox(s){const parts=s.trim().split(/[\s,，]+/).filter(Boolean);if(parts.length!==4)return [];return parts.map(Number)}
function status(s,force=false,error=false){if(running&&!force)return;const el=document.getElementById('status');el.textContent=s;el.classList.toggle('error',error)}
function outputTag(a){return a.map(x=>(x<0?'m':'p')+String(Math.round(Math.abs(x)*1000000)).padStart(9,'0')).join('-')}
function outputDirectory(a){
 const source=baseMapBox.value+(lakeContoursBox.checked?'-lake':'')+'-z'+mapZoomBox.value;
 return 'map-ui-'+source+'-'+outputTag(a);
}
function areaKm2(a){const r=6371,rad=Math.PI/180;return r*r*(a[3]-a[1])*rad*(Math.sin(a[2]*rad)-Math.sin(a[0]*rad))}
// USGS選択時に、保存範囲が米国から大きく外れていないかを確認する。
function isPlausibleUsgsArea(a){return a[0]>=18&&a[2]<=72&&a[1]>=-180&&a[3]<=-60}
// 国土地理院タイルは日本周辺を対象とするため、米国の保存範囲を誤用しない。
function isPlausibleGsiArea(a){return a[0]>=20&&a[2]<=46&&a[1]>=122&&a[3]<=154}
// 試験済み範囲の実測値を基準に、面積比で容量を概算する。
function updateEstimate(){
 if(!bbox)return;
 const reference=areaKm2([35.140,139.130,35.330,139.590]);
 const zoom=Number(mapZoomBox.value);
 const zoomFactor=4**(zoom-15);
 const mib=Math.round(870*areaKm2(bbox)/reference*zoomFactor), mb=Math.round(mib*1.048576);
 const el=document.getElementById('estimate');
 const outsideUsMainland=baseMapBox.value.startsWith('usgs_')&&
  (bbox[0]<24||bbox[2]>50||bbox[1]<-125||bbox[3]>-66);
 el.className='note '+(outsideUsMainland||mb>1000?'warning':'good');
 el.textContent=t('estimate',Math.round(areaKm2(bbox)),zoom,mib,mb,outsideUsMainland);
}
// 現在の入力値からPowerShellコマンド欄を再生成する。
function updateCommand(){
 const a=parseBox(box.value),dest=copyTo.value.trim(),name=mapName.value.trim();
 if(!valid(a)||!dest||!imcExePath||!imcTemplatePath){commandBox.value='';return}
 const q=v=>"'"+String(v).replace(/'/g,"''")+"'";
 const args=[pythonExecutable,toolRoot.replace(/\\/g,'/')+'/build_at5_map.py',
  '--bbox',...a.map(v=>String(Number(v).toFixed(6))),
  '--imc-exe',imcExePath,'--template-sap',imcTemplatePath,
  '--base-map',baseMapBox.value,'--zoom',mapZoomBox.value,
  '--output-dir',outputDirectory(a),
  '--min-resolution','1','--max-resolution','8192','--filter-alpha','0','--copy-to',dest];
 if(lakeContoursBox.checked)args.push('--lake-contours');
 if(name)args.push('--at5-prefix',name);
 commandBox.value="Set-Location -LiteralPath "+q(toolRoot)+"; & "+args.map(q).join(' ')+
  "; if ($LASTEXITCODE -ne 0) { Write-Host ('Build failed: ' + $LASTEXITCODE) -ForegroundColor Red }";
}
let saveQueue=Promise.resolve();
function connectionError(e){return (language==='ja'?'ローカルサーバーとの通信・設定保存に失敗しました。起動元のターミナルを確認してください。':'Local server communication or settings save failed. Check the launcher terminal.')+' '+String(e)}
function persist(){
 const prefix=mapName.value.trim();
 if(prefix&&!/^[A-Za-z0-9-]{1,32}$/.test(prefix)){
  status(t('nameError'),true,true);
  return Promise.resolve(false);
 }
 const body=JSON.stringify({bbox,copyTo:copyTo.value.trim(),at5Prefix:mapName.value.trim(),imcExe:imcExePath,templateSap:imcTemplatePath,baseMap:baseMapBox.value,zoom:Number(mapZoomBox.value),lakeContours:lakeContoursBox.checked,language,coordinateFormat:coordinateFormatBox.value});
 saveQueue=saveQueue.then(async()=>{const r=await fetch('/state',{method:'POST',headers:{'Content-Type':'application/json'},body});if(!r.ok){const j=await r.json();status(j.error||String(r.status),true,true);return false}return true}).catch(e=>{status(connectionError(e),true,true);return false});
 return saveQueue;
}
coordinateFormatBox.onchange=()=>{updateCoordinateReadout();persist()};
languageBox.onchange=async()=>{language=languageBox.value==='ja'?'ja':'en';applyLanguage();status(t('rangeUpdated'));await persist()};
// Enter確定時に入力範囲を地図へ反映する。Shift+Enterは改行。
box.addEventListener('keydown',e=>{
 if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();setBox(parseBox(box.value),true,true)}
});
copyTo.onchange=()=>{updateCommand();persist()};
document.getElementById('browseOutput').onclick=async()=>{
 try{
  const r=await fetch('/select-output-dir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialDir:copyTo.value.trim()})});
  const j=await r.json();if(!r.ok)throw Error(j.error||t('folderPickerError'));
  if(j.path){copyTo.value=j.path;updateCommand();await persist();status(t('outputSaved'))}
 }catch(e){status(String(e))}
};
mapName.oninput=()=>{updateCommand();const name=mapName.value.trim();if(name&&!/^[A-Za-z0-9-]{1,32}$/.test(name))status(t('nameError'),true,true);else if(document.getElementById('status').classList.contains('error')&&document.getElementById('status').textContent===t('nameError'))status(t('rangeUpdated'),true)};
mapName.onchange=()=>{persist()};
baseMapBox.onchange=()=>{
 if(!supportsContours(baseMapBox.value))lakeContoursBox.checked=false;
 refreshMapLayers();
 if(isCaSource(baseMapBox.value)&&bbox&&!isPlausibleCaArea(bbox)){
  setBox(CA_DEFAULT_BBOX,true,true);status(t('caAreaReset'),true);
 }else if(baseMapBox.value.startsWith('usgs_')&&bbox&&!isPlausibleUsgsArea(bbox)){
  setBox(US_DEFAULT_BBOX,true,true);
  status(t('usgsAreaReset'),true);
 }else if(isGsiSource(baseMapBox.value)&&bbox&&!isPlausibleGsiArea(bbox)){
  setBox([35.140,139.130,35.330,139.590],true,true);
  status(t('gsiAreaReset'),true);
 }else if(bbox){map.invalidateSize(true);map.fitBounds([[bbox[0],bbox[1]],[bbox[2],bbox[3]]],{padding:[12,12]})}
 updateCommand();updateEstimate();persist()
};
lakeContoursBox.onchange=()=>{refreshMapLayers();updateCommand();persist()};
mapZoomBox.onchange=()=>{refreshMapLayers();updateCommand();updateEstimate();persist()};
document.getElementById('imcSettings').onclick=()=>{imcPath.value=imcExePath;imcPathError.textContent='';imcDialog.showModal()};
document.getElementById('browseImc').onclick=async()=>{
 try{
  const r=await fetch('/select-imc-exe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialPath:imcPath.value.trim()||imcExePath})});
  const j=await r.json();if(!r.ok)throw Error(j.error||t('filePickerError'));
  if(j.path){imcPath.value=j.path;imcPathError.textContent='';}
 }catch(e){imcPathError.textContent=String(e)}
};
document.getElementById('cancelImc').onclick=()=>imcDialog.close();
document.getElementById('saveImc').onclick=async()=>{
 const path=imcPath.value.trim();
 if(!path){imcPathError.textContent=t('imcPathRequired');return}
 const button=document.getElementById('saveImc');button.disabled=true;imcPathError.textContent=t('imcChecking');
 try{
  const r=await fetch('/imc-settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({imcExe:path})});
  const j=await r.json();if(!r.ok)throw Error(j.error||t('imcSetError'));
  imcExePath=j.imcExe;imcTemplatePath=j.templateSap||'';imcStatus.dataset.i18n='imcValid';imcStatus.textContent=t('imcValid');imcDialog.close();await persist();updateCommand();status(t('imcSaved'));
 }catch(e){imcPathError.textContent=String(e)}
 finally{button.disabled=false}
};
document.getElementById('selectMode').onclick=e=>{selectMode=!selectMode;e.currentTarget.textContent=t(selectMode?'selectOn':'selectOff');e.currentTarget.classList.toggle('primary',selectMode);map.dragging[selectMode?'disable':'enable']()};
// 範囲選択中だけ、地図ドラッグを矩形指定として扱う。
map.on('mousedown',e=>{if(!selectMode||e.originalEvent.button!==0)return;dragStart=e.latlng;dragEnd=e.latlng;if(rect)map.removeLayer(rect);rect=L.rectangle([dragStart,dragStart],{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map)});
map.on('mousemove',e=>{if(dragStart&&rect){dragEnd=e.latlng;rect.setBounds(L.latLngBounds(dragStart,dragEnd))}});
function finishRange(end){
 if(!dragStart)return;
 const start=dragStart;dragStart=null;dragEnd=null;
 const bounds=L.latLngBounds(start,end),sw=bounds.getSouthWest(),ne=bounds.getNorthEast();
 if(sw.lat===ne.lat||sw.lng===ne.lng)return;
 const selected=[sw.lat,sw.lng,ne.lat,ne.lng];
 if(isCaSource(baseMapBox.value)&&!isPlausibleCaArea(selected)){status(t('caCoordinateMismatch'),true);return}
 if(baseMapBox.value.startsWith('usgs_')&&!isPlausibleUsgsArea(selected)){
  status(t('usgsCoordinateMismatch'),true);
  return;
 }
 setBox(selected);
}
// 範囲選択はLeafletが変換した座標を使い、画面表示と入力座標のずれを防ぐ。
map.on('mouseup',e=>finishRange(e.latlng));
// 地図の外でマウスを離した場合は、地図内で最後に取得した地点を範囲の終点にする。
document.addEventListener('mouseup',()=>{if(dragStart)finishRange(dragEnd||dragStart)});
// 必須項目を確認してから、ローカルサーバー経由でPowerShellを起動する。
document.getElementById('runPowerShell').onclick=async()=>{
 if(running)return;
 let a=parseBox(box.value),dest=copyTo.value.trim(),name=mapName.value.trim(),imc=imcExePath,command=commandBox.value.trim();
 if(!valid(a)){status(t('bboxError'));return}
 if(isCaSource(baseMapBox.value)&&!isPlausibleCaArea(a)){status(t('caCoordinateMismatch'),true);return}
 if(baseMapBox.value.startsWith('usgs_')&&!isPlausibleUsgsArea(a)){status(t('usgsCoordinateMismatch'),true);return}
 if(isGsiSource(baseMapBox.value)&&!isPlausibleGsiArea(a)){status(t('gsiCoordinateMismatch'),true);return}
 if(!dest){status(t('outputMissing'));return}
 if(!imc){imcDialog.showModal();return}
 if(name&&!/^[A-Za-z0-9-]{1,32}$/.test(name)){status(t('nameError'));return}
 if(!command){status(t('commandError'));return}
 if(baseMapBox.value==='usgs_imagery'){
  if(a[0]<24||a[2]>50||a[1]<-125||a[3]>-66){status(language==='ja'?'USGS航空写真は米国本土周辺の限定範囲のみ対応します。':'USGS imagery is restricted to the contiguous-US bounding region.',true,true);return}
  if(!confirm(language==='ja'?'選択範囲の航空写真について取得・変換の権利を確認済みですか？ 未確認の場合はキャンセルしてください。':'Have you verified the rights to download and convert imagery for this area? Cancel if not verified.'))return;
  if(command.includes("; if ($LASTEXITCODE"))command=command.replace("; if ($LASTEXITCODE", " '--confirm-imagery-rights'; if ($LASTEXITCODE");
  else if(!command.includes('--confirm-imagery-rights')){status(language==='ja'?'編集したコマンドに --confirm-imagery-rights を指定してください。':'Add --confirm-imagery-rights to the edited build command.',true);return}
 }
 try{if(!await persist())return;const r=await fetch('/powershell',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bbox:a,copyTo:dest,at5Prefix:name,imcExe:imc,command,baseMap:baseMapBox.value,zoom:Number(mapZoomBox.value),lakeContours:lakeContoursBox.checked,language,coordinateFormat:coordinateFormatBox.value})});const j=await r.json();if(!r.ok)throw Error(j.error||t('powershellError'));running=true;document.getElementById('runPowerShell').disabled=true;status(t('buildRunning'),true);poll()}catch(e){status(connectionError(e),true,true)}
};
async function poll(){
 try{const r=await fetch('/log');const j=await r.json();
 if(j.running){setTimeout(poll,1200)}else{running=false;document.getElementById('runPowerShell').disabled=false;status(j.resultKey?t(j.resultKey):t('buildEnded'))}
 }catch(e){setTimeout(poll,2000)}
}
checkVersion();
(async()=>{try{const s=await (await fetch('/state')).json();language=s.language==='ja'||s.language==='en'?s.language:__DEFAULT_LANGUAGE_JSON__;coordinateFormatBox.value=s.coordinateFormat==='DMS'?'DMS':'DDM';copyTo.value=s.copyTo||copyTo.value;mapName.value=s.at5Prefix||'';baseMapBox.value=s.baseMap||'standard';mapZoomBox.value=String(s.zoom||15);lakeContoursBox.checked=Boolean(s.lakeContours)&&supportsContours(s.baseMap||'standard');imcExePath=s.imcExe||'';imcTemplatePath=s.templateSap||'';imcStatus.dataset.i18n=s.imcValid?'imcValid':'imcMissing';imcStatus.textContent=t(imcStatus.dataset.i18n);let initialBox=s.bbox||[35.140,139.130,35.330,139.590];const resetUsgsArea=baseMapBox.value.startsWith('usgs_')&&!isPlausibleUsgsArea(initialBox);const resetCaArea=isCaSource(baseMapBox.value)&&!isPlausibleCaArea(initialBox);const resetGsiArea=isGsiSource(baseMapBox.value)&&!isPlausibleGsiArea(initialBox);if(resetCaArea)initialBox=CA_DEFAULT_BBOX;else if(resetUsgsArea)initialBox=US_DEFAULT_BBOX;else if(resetGsiArea)initialBox=[35.140,139.130,35.330,139.590];map.setView([(initialBox[0]+initialBox[2])/2,(initialBox[1]+initialBox[3])/2],10);applyLanguage();setBox(initialBox,resetCaArea||resetUsgsArea||resetGsiArea,true);status(resetCaArea?t('caAreaReset'):resetUsgsArea?t('usgsAreaReset'):resetGsiArea?t('gsiAreaReset'):t('rangeLoaded'));if(!s.imcValid)imcDialog.showModal()}catch(e){language=__DEFAULT_LANGUAGE_JSON__;map.setView([35.24,139.36],10);applyLanguage();setBox([35.140,139.130,35.330,139.590],false,true);imcStatus.dataset.i18n='imcUnset';imcStatus.textContent=t('imcUnset');imcDialog.showModal();status(connectionError(e),true,true)}})();
async function restoreBuildStatus(){
 try{
  const j=await (await fetch('/log')).json();
  if(j.running){
   running=true;
   document.getElementById('runPowerShell').disabled=true;
   status(t('buildRunning'),true);
   poll();
  }
 }catch(e){}
}
restoreBuildStatus();
</script>
</body>
</html>
"""

# UIとビルドの状態をまとめて管理する。
class AppState:
    # 実行状態、ログ、排他制御用ロックを初期化する。
    def __init__(self):
        self.lock = threading.Lock()
        self.settings_lock = threading.RLock()
        self.running = False
        self.log = ""
        self.result = ""
        self.run_id = None

    # 前回の入力値を設定ファイルから読み込み、未設定項目は既定値で補う。
    def read_saved(self):
        default_bbox, default_base_map = initial_region_defaults()
        defaults = {"bbox": default_bbox, "copyTo": DEFAULT_COPY_TO, "at5Prefix": "",
                    "imcExe": DEFAULT_IMC_EXE, "templateSap": "",
                    "baseMap": default_base_map, "zoom": DEFAULT_ZOOM,
                    "lakeContours": DEFAULT_LAKE_CONTOURS, "language": DEFAULT_LANGUAGE,
                    "coordinateFormat": "DDM"}
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            result = {key: data.get(key, value) for key, value in defaults.items()}
            if result["language"] not in ("ja", "en"):
                result["language"] = DEFAULT_LANGUAGE
            if result["coordinateFormat"] not in ("DDM", "DMS"):
                result["coordinateFormat"] = "DDM"
            exe = Path(str(result["imcExe"]).strip()) if result["imcExe"] else None
            template = Path(str(result["templateSap"]).strip()) if result["templateSap"] else None
            result["imcValid"] = bool(exe and exe.is_file() and template and template.is_file())
            return result
        except (OSError, ValueError, TypeError):
            return {**defaults, "imcValid": False}

    # 範囲や出力先、IMCの場所を検証してユーザー設定へ保存する。
    def save(self, data):
        with self.settings_lock:
            return self._save(data)

    def _save(self, data):
        bbox = validate_bbox(data.get("bbox"))
        copy_to = str(data.get("copyTo", DEFAULT_COPY_TO)).strip()
        at5_prefix = validate_at5_prefix(data.get("at5Prefix", ""))
        previous = self.read_saved()
        imc_exe = str(data.get("imcExe", previous.get("imcExe", DEFAULT_IMC_EXE))).strip()
        template_sap = str(data.get("templateSap", previous.get("templateSap", ""))).strip()
        base_map = str(data.get("baseMap", previous.get("baseMap", DEFAULT_BASE_MAP)))
        zoom = int(data.get("zoom", previous.get("zoom", DEFAULT_ZOOM)))
        lake_contours = bool(data.get("lakeContours", previous.get("lakeContours", DEFAULT_LAKE_CONTOURS)))
        language = str(data.get("language", previous.get("language", DEFAULT_LANGUAGE)))
        coordinate_format = str(data.get("coordinateFormat", previous.get("coordinateFormat", "DDM")))
        if coordinate_format not in ("DDM", "DMS"):
            raise ValueError("Coordinate format must be DDM or DMS")
        if language not in ("ja", "en"):
            raise ValueError("Language must be ja or en")
        if base_map not in ("standard", "aerial", "usgs_imagery", "usgs_topo", "cbmt", "ca_satellite"):
            raise ValueError("背景地図の指定が不正です")
        if zoom not in (15, 16, 17):
            raise ValueError("ズームレベルは15～17から選択してください")
        if base_map == "usgs_imagery" and zoom > 16:
            raise ValueError("USGS航空写真の出力ズームレベルはZL15またはZL16です")
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        saved = {"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                 "imcExe": imc_exe, "templateSap": template_sap,
                 "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours,
                 "language": language, "coordinateFormat": coordinate_format}
        # Write atomically so concurrent reads never observe truncated JSON.
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE_DIR, delete=False) as stream:
                tmp = Path(stream.name)
                json.dump(saved, stream, ensure_ascii=False, indent=2)
            os.replace(tmp, STATE_FILE)
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()
        return saved

    # IMC実行ファイルを確認し、Raster Mode設定を検出して保存する。
    def set_imc(self, data):
        raw_path = str(data.get("imcExe", "")).strip().strip('"')
        if not raw_path:
            raise ValueError("InsightMapCreator.exeのパスを入力してください")
        imc_exe = Path(raw_path).expanduser().resolve()
        if not imc_exe.is_file():
            raise FileNotFoundError(f"InsightMapCreator.exeがありません: {imc_exe}")
        template_sap = find_raster_template(imc_exe)
        saved = self.read_saved()
        saved["imcExe"] = str(imc_exe)
        saved["templateSap"] = str(template_sap)
        result = self.save(saved)
        result["imcConfigured"] = True
        return result

    # ブラウザーから受け取った設定を確認し、ビルドをバックグラウンドで開始する。
    def start_build(self, data):
        with self.lock:
            if self.running:
                raise RuntimeError("Buildはすでに実行中です")
            bbox = validate_bbox(data.get("bbox"))
            copy_to = str(data.get("copyTo", "")).strip()
            at5_prefix = validate_at5_prefix(data.get("at5Prefix", ""))
            base_map = str(data.get("baseMap", DEFAULT_BASE_MAP))
            zoom = int(data.get("zoom", DEFAULT_ZOOM))
            lake_contours = bool(data.get("lakeContours", DEFAULT_LAKE_CONTOURS))
            if base_map not in ("standard", "aerial", "usgs_imagery", "usgs_topo", "cbmt", "ca_satellite") or zoom not in (15, 16, 17):
                raise ValueError("背景地図またはズームレベルの指定が不正です")
            if base_map == "usgs_imagery" and zoom > 16:
                raise ValueError("USGS航空写真の出力ズームレベルはZL15またはZL16です")
            if base_map.startswith("usgs_") and not plausible_usgs_area(bbox):
                raise ValueError("USGS地図の範囲と座標が一致しません。地図上の選択範囲を確認してください")
            if base_map in ("cbmt", "ca_satellite") and not plausible_ca_area(bbox):
                raise ValueError("CBMT地図はカナダ周辺の範囲を指定してください")
            if base_map in ("standard", "aerial") and not plausible_gsi_area(bbox):
                raise ValueError("国土地理院地図の範囲と座標が一致しません。日本周辺の範囲を選択してください")
            saved = self.read_saved()
            imc_exe = Path(str(data.get("imcExe") or saved.get("imcExe", "")).strip()).expanduser()
            template_sap = Path(str(saved.get("templateSap", "")).strip()) if saved.get("templateSap") else None
            if not copy_to:
                raise ValueError("出力先パスを指定してください")
            if not Path(copy_to).is_dir():
                raise ValueError(f"出力先フォルダーがありません: {copy_to}")
            if not imc_exe.is_file():
                raise FileNotFoundError(f"InsightMapCreator.exeがありません: {imc_exe}")
            if template_sap is None or not template_sap.is_file():
                template_sap = find_raster_template(imc_exe)
            if not BUILDER.is_file():
                raise FileNotFoundError(f"Buildスクリプトがありません: {BUILDER}")
            self.save({"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                       "imcExe": str(imc_exe), "templateSap": str(template_sap),
                       "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours})
            self.running = True
            self.log = ""
            self.result = "buildRunning"

        # 変換スクリプトを実行し、進行ログと終了結果を状態へ反映する。
        def worker():
            command = [
                sys.executable, str(BUILDER),
                "--bbox", *[str(v) for v in bbox],
                "--zoom", str(zoom), "--base-map", base_map,
                *(["--lake-contours"] if lake_contours else []),
                "--imc-exe", str(imc_exe),
                "--template-sap", str(template_sap),
                "--output-dir", output_dir_for_bbox(bbox, base_map, zoom, lake_contours),
                "--min-resolution", "1",
                "--max-resolution", "8192",
                "--filter-alpha", "0",
                "--copy-to", copy_to,
            ]
            if at5_prefix:
                command.extend(["--at5-prefix", at5_prefix])
            try:
                proc = subprocess.Popen(
                    command, cwd=ROOT, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                    errors="replace", bufsize=1,
                )
                chunks = []
                assert proc.stdout is not None
                for line in proc.stdout:
                    chunks.append(line)
                    with self.lock:
                        self.log = "".join(chunks[-500:])
                code = proc.wait()
                with self.lock:
                    self.result = "buildDone" if code == 0 else "buildFailed"
            except Exception as exc:
                with self.lock:
                    self.log += f"\n{exc}\n"
                    self.result = "buildFailed"
            finally:
                with self.lock:
                    self.running = False

        threading.Thread(target=worker, daemon=True).start()

    # 編集済みのPowerShellコマンドを別ウィンドウで実行する。
    def launch_powershell(self, data, completion_url):
        if os.name != "nt":
            raise RuntimeError("PowerShell実行ボタンはWindows上で起動した場合に使えます")
        with self.lock:
            if self.running:
                raise RuntimeError("Buildはすでに実行中です")
        bbox = validate_bbox(data.get("bbox"))
        copy_to = str(data.get("copyTo", "")).strip()
        at5_prefix = validate_at5_prefix(data.get("at5Prefix", ""))
        saved = self.read_saved()
        imc_exe = Path(str(data.get("imcExe") or saved.get("imcExe", "")).strip()).expanduser()
        template_sap = Path(str(saved.get("templateSap", "").strip())) if saved.get("templateSap") else None
        if not copy_to:
            raise ValueError("出力先パスを指定してください")
        if not Path(copy_to).is_dir():
            raise ValueError(f"出力先フォルダーがありません: {copy_to}")
        if not imc_exe.is_file():
            raise FileNotFoundError(f"InsightMapCreator.exeがありません: {imc_exe}")
        if template_sap is None or not template_sap.is_file():
            template_sap = find_raster_template(imc_exe)
        if not BUILDER.is_file():
            raise FileNotFoundError(f"Buildスクリプトがありません: {BUILDER}")
        base_map = str(data.get("baseMap", DEFAULT_BASE_MAP))
        zoom = int(data.get("zoom", DEFAULT_ZOOM))
        lake_contours = bool(data.get("lakeContours", DEFAULT_LAKE_CONTOURS))
        if base_map.startswith("usgs_") and not plausible_usgs_area(bbox):
            raise ValueError("USGS地図の範囲と座標が一致しません。地図上の選択範囲を確認してください")
        if base_map in ("cbmt", "ca_satellite") and not plausible_ca_area(bbox):
            raise ValueError("CBMT地図はカナダ周辺の範囲を指定してください")
        if base_map in ("standard", "aerial") and not plausible_gsi_area(bbox):
            raise ValueError("国土地理院地図の範囲と座標が一致しません。日本周辺の範囲を選択してください")
        self.save({"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                   "imcExe": str(imc_exe), "templateSap": str(template_sap),
                   "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours,
                   "language": data.get("language", saved.get("language", DEFAULT_LANGUAGE)),
                    "coordinateFormat": data.get("coordinateFormat", saved.get("coordinateFormat", "DDM"))})
        ps_command = str(data.get("command", "")).strip()
        if not ps_command:
            raise ValueError("PowerShellコマンドが空です")

        # Buildの終了コードにかかわらず、finallyからUIへ完了を通知する。
        run_id = uuid.uuid4().hex
        safe_url = completion_url.replace("'", "''")
        wrapped_command = f"""
$__at5BuildExitCode = 0
try {{
{ps_command}
    if ($null -ne $LASTEXITCODE) {{ $__at5BuildExitCode = [int]$LASTEXITCODE }}
}} catch {{
    $__at5BuildExitCode = 1
    Write-Error $_
}} finally {{
    try {{
        $body = @{{ runId = '{run_id}'; exitCode = $__at5BuildExitCode }} | ConvertTo-Json -Compress
        Invoke-RestMethod -Uri '{safe_url}' -Method Post -ContentType 'application/json' -Body $body | Out-Null
    }} catch {{
        Write-Host 'UIへのBuild完了通知に失敗しました。'
    }}
}}
"""
        with self.lock:
            self.running = True
            self.run_id = run_id
            self.log = ""
            self.result = "buildRunning"
        try:
            proc = subprocess.Popen(
                ["powershell.exe", "-NoExit", "-Command", wrapped_command],
                cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        except Exception:
            with self.lock:
                if self.run_id == run_id:
                    self.running = False
                    self.run_id = None
                    self.result = "buildFailed"
            raise

        # 通知が届かずにPowerShellが閉じた場合も、UIの実行中状態を解除する。
        def wait_for_powershell():
            proc.wait()
            with self.lock:
                if self.running and self.run_id == run_id:
                    self.running = False
                    self.run_id = None
                    self.result = "buildEnded"
        threading.Thread(target=wait_for_powershell, daemon=True).start()

    # UIから届いたBuild完了通知を、現在の実行に限って反映する。
    def finish_powershell(self, data):
        run_id = str(data.get("runId", ""))
        try:
            exit_code = int(data.get("exitCode", 1))
        except (TypeError, ValueError):
            exit_code = 1
        with self.lock:
            if not self.running or run_id != self.run_id:
                return False
            self.running = False
            self.run_id = None
            self.result = "buildDone" if exit_code == 0 else "buildFailed"
            return True

state = AppState()

# 地図の種類、ズーム、範囲から再利用時に混ざらない作業フォルダー名を作る。
def output_dir_for_bbox(bbox, base_map=DEFAULT_BASE_MAP, zoom=DEFAULT_ZOOM,
                        lake_contours=DEFAULT_LAKE_CONTOURS):
    tag = "-".join(("m" if value < 0 else "p") + f"{round(abs(value) * 1_000_000):09d}" for value in bbox)
    source = base_map + ("-lake" if lake_contours else "") + f"-z{zoom}"
    return f"map-ui-{source}-{tag}"

# 南・西・北・東の順と緯度経度の範囲を検証する。
def validate_bbox(value):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError("bboxは南・西・北・東の4数値で指定してください")
    try:
        bbox = [float(v) for v in value]
    except (TypeError, ValueError):
        raise ValueError("bboxに数値以外が含まれています")
    south, west, north, east = bbox
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        raise ValueError("bboxの範囲または南西北東の順を確認してください")
    return bbox


# 米国のUSGS画像取得と明らかに離れた座標をBuild前に検出する。
def plausible_usgs_area(bbox):
    south, west, north, east = bbox
    return south >= 18 and north <= 72 and west >= -180 and east <= -60

# 国土地理院の地図タイルを日本周辺以外の座標で誤って取得しない。
def plausible_ca_area(bbox):
    south, west, north, east = bbox
    return 41 <= south < north <= 84 and -141.5 <= west < east <= -52


def plausible_gsi_area(bbox):
    south, west, north, east = bbox
    return south >= 20 and north <= 46 and west >= 122 and east <= 154

# Windowsのフォルダー選択画面でAT5の保存先を選ぶ。
def select_output_directory(data):
    if os.name != "nt":
        raise RuntimeError("フォルダー選択画面はWindows上で利用できます")
    import tkinter as tk
    from tkinter import filedialog

    initial = str(data.get("initialDir", "")).strip().strip('"')
    initial_path = Path(initial).expanduser() if initial else Path.home()
    if not initial_path.is_dir():
        initial_path = initial_path.parent if initial_path.parent.is_dir() else Path.home()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askdirectory(
            parent=root,
            title="出力先フォルダーを選択",
            initialdir=str(initial_path),
            mustexist=True,
        )
    finally:
        root.destroy()
    return {"path": selected} if selected else {"cancelled": True}


# Windowsのファイル選択画面でInsightMapCreator.exeを選ぶ。
def select_imc_executable(data):
    if os.name != "nt":
        raise RuntimeError("ファイル選択画面はWindows上で利用できます")
    import tkinter as tk
    from tkinter import filedialog

    initial = str(data.get("initialPath", "")).strip().strip('"')
    initial_path = Path(initial).expanduser() if initial else Path.home()
    initial_dir = initial_path.parent if initial_path.is_file() else initial_path
    if not initial_dir.is_dir():
        initial_dir = initial_dir.parent if initial_dir.parent.is_dir() else Path.home()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askopenfilename(
            parent=root,
            title="InsightMapCreator.exeを選択",
            initialdir=str(initial_dir),
            filetypes=(("InsightMapCreator.exe", "InsightMapCreator.exe"),
                       ("実行ファイル", "*.exe"),
                       ("すべてのファイル", "*.*")),
        )
    finally:
        root.destroy()
    return {"path": selected} if selected else {"cancelled": True}


# AT5名に使う先頭文字を許可文字と長さで検証する。
def validate_at5_prefix(value):
    prefix = str(value or "").strip()
    if prefix and not all(char.isascii() and (char.isalnum() or char == "-") for char in prefix):
        raise ValueError("AT5名の先頭文字は半角英数字とハイフンで指定してください")
    if len(prefix) > 32:
        raise ValueError("AT5名の先頭文字は32文字以内で指定してください")
    return prefix

# ローカルブラウザー画面からのHTTP要求を処理する。
class Handler(BaseHTTPRequestHandler):
    # 画面、保存設定、実行状況のGET要求を返す。
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            body = HTML.replace("__PYTHON_EXECUTABLE_JSON__", json.dumps(sys.executable)).replace("__TOOL_ROOT_JSON__", json.dumps(str(ROOT))).replace("__TOOL_VERSION__", TOOL_VERSION).replace("__DEFAULT_LANGUAGE_JSON__", json.dumps(DEFAULT_LANGUAGE)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/version-check":
            checker = getattr(self.server, "version_check", None)
            self.send_json(200, {"newer": checker.wait() if checker else None})
        elif path.startswith("/manitoba-contours/"):
            try:
                from map_raster_source import fetch_tile, inverse_world_pixel, TILE_SIZE
                _, _, zs, xs, ys = path.split("/")
                z, x, y = int(zs), int(xs), int(ys.removesuffix(".png"))
                if not (11 <= z <= 17 and 0 <= x < 2**z and 0 <= y < 2**z):
                    raise ValueError("Invalid contour tile coordinates")
                west, north = inverse_world_pixel(x*TILE_SIZE, y*TILE_SIZE, z)
                east, south = inverse_world_pixel((x+1)*TILE_SIZE, (y+1)*TILE_SIZE, z)
                if east < -102 or west > -88 or north < 49 or south > 60:
                    self.send_error(404)
                    return
                tile = fetch_tile(z, x, y, STATE_DIR / "preview-cache",
                                  source="manitoba_contours", optional=True)
                stream = io.BytesIO()
                tile.save(stream, format="PNG")
                body = stream.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "private, max-age=3600")
                self.end_headers()
                self.wfile.write(body)
            except ValueError:
                self.send_error(400)
            except (OSError, RuntimeError):
                self.send_error(502, "Manitoba contour tile unavailable")
        elif path == "/state":
            self.send_json(200, state.read_saved())
        elif path == "/log":
            with state.lock:
                self.send_json(200, {"running": state.running, "log": state.log,
                                     "resultKey": state.result})
        else:
            self.send_error(404)

    # 設定保存、パス選択、変換起動のPOST要求を振り分ける。
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if path == "/select-output-dir":
                self.send_json(200, select_output_directory(data))
            elif path == "/select-imc-exe":
                self.send_json(200, select_imc_executable(data))
            elif path == "/imc-settings":
                self.send_json(200, state.set_imc(data))
            elif path == "/state":
                self.send_json(200, state.save(data))
            elif path == "/build":
                state.start_build(data)
                self.send_json(202, {"started": True})
            elif path == "/powershell":
                completion_url = f"http://127.0.0.1:{self.server.server_port}/build-finished"
                state.launch_powershell(data, completion_url)
                self.send_json(202, {"started": True, "message": "Buildを実行中です。詳細はPowerShellで確認できます。"})
            elif path == "/build-finished":
                accepted = state.finish_powershell(data)
                self.send_json(200, {"accepted": accepted})
            else:
                self.send_error(404)
        except Exception as exc:
            print(f"HTTP POST {path}: {exc}", file=sys.stderr, flush=True)
            if not isinstance(exc, ValueError):
                traceback.print_exc()
            self.send_json(400, {"error": str(exc)})

    # JSONデータをHTTPレスポンスとして返す。
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # 標準HTTPサーバーのアクセスログ出力を抑制する。
    def log_message(self, fmt, *args):
        pass

# ローカル専用Webサーバーを起動し、ブラウザーで画面を開く。
def main():
    if sys.version_info < (3, 9):
        raise SystemExit("Python 3.9 or later is required.")
    if not BUILDER.is_file():
        raise SystemExit(f"Buildスクリプトがありません: {BUILDER}")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.version_check = VersionCheck(TOOL_VERSION, STATE_DIR / "version-check.json")
    server.version_check.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"AT5範囲設定UI: {url}", flush=True)
    print("ブラウザーの利用中は、この起動元ターミナルを閉じないでください。 / Keep this launcher terminal open while using the browser.", flush=True)
    print(f"範囲設定の保存先: {STATE_FILE}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n終了します")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
