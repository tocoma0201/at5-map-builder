#!/usr/bin/env python3
"""範囲を選び、AT5地図の作成を実行するローカルブラウザー画面。

Python標準ライブラリーで動作し、背景地図の表示にはブラウザーの通信を使う。
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from collections import deque, OrderedDict
import ctypes
import json
import locale
import os
import subprocess
import sys
import threading
import tempfile
import shutil
import re
import io
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from configure_imc_raster_sap import ImcConfigurationError, find_raster_template
from version_check import ReleaseCheck, download_package
from map_providers import (BASE_MAPS, REGIONS, TILE_SOURCES, ui_configuration,
                           plausible_area, validate_area, validate_ui_zoom, intersects_tile, test_preset)
from html import escape as html_escape

ROOT = Path(__file__).resolve().parent
BUILDER = ROOT / "build_at5_map.py"
DEFAULT_BBOX = REGIONS["JP"]["default_bbox"]
US_DEFAULT_BBOX = REGIONS["US"]["default_bbox"]
CA_DEFAULT_BBOX = REGIONS["CA"]["default_bbox"]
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
    region = REGIONS.get(windows_country_code(), REGIONS["US"])
    return region["default_bbox"], region["default_source"]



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
header{padding:10px 16px;background:#173c58;color:white;display:flex;justify-content:space-between;align-items:center;gap:16px} h1{font-size:19px;margin:0} .version{font-size:13px;color:#d8e7f1;white-space:nowrap}.version-notice{font-size:12px;color:#d8e7f1;font-weight:400;white-space:nowrap}.header-tools{display:flex;align-items:center;gap:12px}.version-link{width:auto;background:transparent;border:0;padding:0;color:inherit;display:inline-flex;gap:8px;align-items:center;white-space:nowrap}.version-link:disabled{opacity:1;cursor:default;background:transparent;color:inherit;border:0}.version-link:not(:disabled):hover,.version-link:not(:disabled):focus-visible{text-decoration:underline}.header-tools label{display:inline;margin:0;color:white;font-size:13px}.header-tools select{width:auto;padding:4px 8px;font-size:13px}
main{display:grid;grid-template-columns:minmax(330px,390px) 1fr;min-height:calc(100vh - 48px)}
aside{padding:14px;border-right:1px solid #ccd4da;overflow:auto}
#map{height:calc(100vh - 48px);min-height:520px}
label{display:block;font-weight:600;margin:11px 0 4px}
input,textarea,button,select{font:inherit;padding:8px;border:1px solid #aab6bf;border-radius:5px;width:100%}
input[type=checkbox]{width:auto;vertical-align:middle;margin-right:6px}
textarea{height:62px;resize:vertical} button{cursor:pointer;background:#eef4f7} button:disabled{opacity:.55;cursor:not-allowed;background:#a9b4bb;color:#f7fafb;border-color:#a9b4bb}
.map-option{margin:8px 0}.map-option label{margin-top:8px}.map-option .note{margin:4px 0}
.path-picker{display:flex;gap:6px}.path-picker input{flex:1;min-width:0}.path-picker button{width:auto;white-space:nowrap}
[hidden]{display:none!important}.actions{display:flex;gap:8px;margin-top:8px}.actions button{flex:1}
.primary{background:#176b9b;color:white;border-color:#176b9b}
.good{background:#e8f6ec;color:#175b2b}
.warning{background:#fff0d9;color:#754500}
#imcPathError,#seabathyPathError{overflow-wrap:anywhere;white-space:pre-wrap}
.note{font-size:13px;color:#52606b;line-height:1.45}
.coordinate-readout{margin:6px 0 2px;padding:7px 9px;background:#f4f6f8;border-radius:5px}
.coordinate-heading{display:flex;align-items:center;justify-content:space-between;gap:6px}.coordinate-heading select{width:auto;padding:2px 5px;font-size:12px;flex-shrink:0}
.coordinate-readout strong{color:#263746}.coordinate-readout details{margin-top:4px}
.coordinate-readout summary{cursor:pointer}.coordinate-corners{margin:4px 0 0;padding-left:20px}
dialog{border:1px solid #aab6bf;border-radius:8px;width:min(480px,calc(100vw - 32px));padding:18px;box-shadow:0 12px 32px #0003}dialog::backdrop{background:#0006}dialog h2{margin:0 0 8px;font-size:19px}dialog .actions{margin-top:12px}
#status.error{background:#fde8e8;color:#8b2020;border:1px solid #dc9b9b}
#status{white-space:pre-wrap;background:#f4f6f8;padding:9px;min-height:42px;margin-top:10px}
/* PC/iPadのスタイルを変更せず、電話サイズの表示だけを切り替える。 */
.phone-only{display:none}
.phone-help-row{display:contents}
#map.phone-range-select{touch-action:none}
@media (max-width:600px), (max-width:1100px) and (max-height:600px) and (orientation:landscape){
 body{display:flex;flex-direction:column;height:100vh;height:100dvh;overflow:hidden}
 header{padding:6px 10px;gap:6px;flex-wrap:wrap;flex-shrink:0;justify-content:space-between}
 h1{font-size:15px;line-height:1.25;flex:1 1 160px;min-width:0;overflow-wrap:anywhere}
 .header-tools{gap:6px;flex-wrap:wrap;min-width:0}
 .header-tools label{display:none}.header-tools select{font-size:16px;min-height:44px}
 .version,.version-notice{font-size:11px;white-space:normal}
 main{position:relative;display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);flex:1;min-height:0;overflow:hidden}
 #map{grid-row:2;grid-column:1;height:100%;min-height:0;min-width:0;z-index:0}
 #phoneMapTools{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:6px 8px;grid-row:1;grid-column:1;background:#f4f6f8}
 #phoneMapTools button{flex:1 1 0;width:auto;min-width:0;min-height:44px;font-size:14px;line-height:1.2}
 #phoneRangeHint{flex-basis:100%;margin:0;font-size:12px;line-height:1.25}
 aside,#phoneLogPanel{grid-column:1;grid-row:1 / span 2;background:white;z-index:2;min-height:0;min-width:0;border:0;overflow:auto;overscroll-behavior:contain;padding:12px}
 aside{display:none}
 body[data-phone-view="menu"] aside{display:block}
 body[data-phone-view="log"] #phoneLogPanel{display:flex}
 body[data-phone-view="menu"] #map,body[data-phone-view="menu"] #phoneMapTools,
 body[data-phone-view="log"] #map,body[data-phone-view="log"] #phoneMapTools{visibility:hidden;pointer-events:none}
 #phoneTabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;padding:5px 8px calc(5px + env(safe-area-inset-bottom,0px));flex-shrink:0;background:#e7eef2;border-top:1px solid #b7c8d4}
 #phoneTabs button{min-height:44px;width:100%;padding:6px;line-height:1.15;font-size:14px;color:#173c58}
 #phoneTabs button[aria-pressed="true"]{background:#173c58;color:#fff;border-color:#173c58}
 .phone-only{display:block}
 .phone-help-row{display:flex;gap:6px;align-items:center}
 .phone-help-row>label{flex:1;min-width:0}
 .phone-help{display:inline-flex!important;align-items:center;justify-content:center;min-width:44px;min-height:44px;width:44px;flex-shrink:0;font-weight:700}
 aside input:not([type=checkbox]),aside select,aside textarea,aside button,dialog input,dialog button{font-size:16px;min-height:44px}
 input[type=checkbox]{width:22px;height:22px;margin:0 8px 0 0}
 aside label:has(input[type=checkbox]){min-height:44px;display:flex;align-items:center}
 aside summary{min-height:44px;padding-block:10px}
 #coordinateReadout{overflow-wrap:anywhere}.coordinate-heading{flex-wrap:wrap}.coordinate-heading strong{flex:1 1 145px}
 .coordinate-heading select{min-width:78px;font-size:16px}
 .path-picker button{min-width:70px;white-space:normal}.actions{flex-wrap:wrap}.actions button{min-width:120px}
 dialog{max-height:calc(100dvh - 24px);overflow:auto;overscroll-behavior:contain}
 #phoneHelpDialog{margin:12px auto auto;line-height:1.5}
 #phoneHelpText{white-space:pre-wrap;overflow-wrap:anywhere}
 #phoneLogPanel{display:none;flex-direction:column;gap:9px}
 #phoneLogPanel h2{margin:0;font-size:18px}
 #phoneLogStatus{margin:0;white-space:pre-wrap;overflow-wrap:anywhere} #phoneLogStatus.log-error{color:#8b2020;background:#fde8e8;padding:6px}
 #phoneLogText{flex:1;min-height:80px;margin:0;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;border:1px solid #ccd4da;border-radius:6px;padding:10px;font:13px/1.5 ui-monospace,monospace;user-select:text;-webkit-user-select:text}
 #phoneCopyLog{min-height:44px}
 #selectMode,#commandLabel,#command,#runPowerShell,#windowsOnlyNote,#backend{display:none}
 #phoneEngine{padding:8px 10px;border:1px solid #ccd4da;border-radius:5px;background:#f4f6f8}
 #phoneBuild{min-height:48px;margin-top:10px}
 #phoneBoxError{margin:4px 0;color:#8b2020}
 #status{overflow-wrap:anywhere}
 .leaflet-control-zoom a{width:44px!important;height:44px!important;line-height:44px!important}
 /* 著作権表示は隠さず、幅を制限して折り返す。 */
 .leaflet-control-attribution{max-width:calc(100vw - 8px);white-space:normal;font-size:10px;line-height:1.25}
}
</style>
</head>
<body>
<header><h1 data-i18n="title">Lowrance魚群探知機用 AT5地図作成ツール</h1><div class="header-tools"><label for="language" data-i18n="languageLabel">Language</label><select id="language" aria-label="Language"><option value="en">English</option><option value="ja">日本語</option></select><button id="versionUpdate" class="version-link" type="button" disabled><span class="version">v__TOOL_VERSION__</span><span id="versionNotice" class="version-notice" hidden></span></button></div></header>
<dialog id="updateConfirmDialog" aria-labelledby="updateConfirmTitle"><h2 id="updateConfirmTitle"></h2><p id="updateConfirmText"></p><div class="actions"><button type="button" id="updateConfirmCancel" autofocus></button><button type="button" class="primary" id="updateConfirmOK">OK</button></div></dialog>
<main>
<aside id="settingsPanel">
__TEST_MODE_BANNER__
<p class="note" data-i18n="mapInstructions">地図は通常ドラッグで移動できます。「範囲選択」をONにした間だけドラッグで範囲を囲めます。座標は「南 西 北 東」の順で入力します。最後に使った範囲は次回も保持されます。</p>
<button id="selectMode" data-i18n="selectOff">範囲選択: OFF（ドラッグで地図移動）</button>
<div class="map-option">
<label for="mapCountry" data-i18n="mapCountryLabel">国・地域</label>
<select id="mapCountry">
__COUNTRY_OPTIONS__
</select>
<label for="baseMap" data-i18n="baseMapLabel">背景地図</label>
<select id="baseMap">
__MAP_OPTIONS__
</select>
<div id="localImageryPanel" hidden>
<label for="localFolder" data-i18n="localFolderLabel">航空写真フォルダー</label>
<div class="path-picker"><input id="localFolder" spellcheck="false"><button id="browseLocal" type="button" data-i18n="browse">参照…</button></div>
<label for="localCredit" data-i18n="localCreditLabel">航空写真の出典（任意）</label>
<input id="localCredit" spellcheck="false">
<button id="scanLocal" type="button" data-i18n="scanLocal">読み込み・プレビュー</button>
<button id="fitLocal" type="button" data-i18n="fitLocal" hidden disabled>航空写真全体を表示</button>
<p class="note" id="localInfo" aria-live="polite"></p>
</div>
<div class="phone-help-row"><label id="lakeContoursLabel" data-i18n-title="lakeContoursTip" title="オンにすると、国土地理院の湖沼図に収録されている湖の等深線が作成する地図に含まれます。湖沼図の等深線は背景地図に焼き込まれるため、魚探上で湖沼図の等深線だけを個別に表示・非表示にはできません。海や未調査の湖沼の等深線は含まれません。"><input id="lakeContours" type="checkbox"><span data-i18n="lakeContours">湖沼図（湖の等深線）を重ねる</span></label><button class="phone-only phone-help" type="button" data-phone-help="lakeContoursLabel" data-help-label="lakeContours" aria-haspopup="dialog">?</button></div>
<div class="phone-help-row"><label for="mapZoom" data-i18n="zoomLabel">出力ズームレベル</label><button class="phone-only phone-help" type="button" data-phone-help="mapZoom" data-help-label="zoomLabel" aria-haspopup="dialog">?</button></div>
<select id="mapZoom" data-i18n-title="zoomTip" title="ZLを1段上げると、地図の細かさ（地上解像度）は約2倍になります。同じ範囲で必要なタイル数・画像データ量は約4倍が目安です。完成容量は写真の内容や圧縮率で変わります。ブラウザーの表示倍率は変わりません。">
<option value="15">ZL 15</option>
<option value="16">ZL 16</option>
<option value="17">ZL 17</option>
</select>
<p class="note" id="mapAvailability" data-i18n="mapAvailability">湖沼図は国土地理院が公開する調査済み湖沼の範囲で利用できます。航空写真・湖沼図の取得範囲は地図上で確認してください。</p>
</div>
<div class="phone-help-row"><label for="bbox" data-i18n="bboxLabel">範囲（南, 西, 北, 東）</label><button class="phone-only phone-help" type="button" data-phone-help="bbox" data-help-label="bboxLabel" aria-haspopup="dialog">?</button></div>
<textarea id="bbox" spellcheck="false" placeholder="35.140, 139.130, 35.330, 139.590" data-i18n-title="bboxTip" title="南, 西, 北, 東の順に入力し、Enterで地図上の選択範囲へ反映します。"></textarea>
<button id="phoneApplyBox" class="phone-only" type="button" data-i18n="phoneApplyBox">地図に反映</button><p id="phoneBoxError" class="phone-only note" role="alert" hidden></p>
<div id="coordinateReadout" class="coordinate-readout note" aria-live="polite">
<div class="coordinate-heading"><strong data-i18n="centerCoordinateLabel">魚探で確認する中心座標</strong><select id="coordinateFormat" aria-label="Coordinate format" data-i18n-title="coordinateFormatTip"><option value="DDM">DDM</option><option value="DMS">DMS</option></select><button class="phone-only phone-help" type="button" data-phone-help="coordinateFormat" data-help-label="centerCoordinateLabel" aria-haspopup="dialog">?</button></div>
<div id="centerCoordinate"></div>
<details><summary data-i18n="cornerCoordinatesLabel">四隅の座標を表示</summary><ul class="coordinate-corners">
<li><span data-i18n="southwestLabel">南西</span>: <span id="southwestCoordinate"></span></li>
<li><span data-i18n="southeastLabel">南東</span>: <span id="southeastCoordinate"></span></li>
<li><span data-i18n="northwestLabel">北西</span>: <span id="northwestCoordinate"></span></li>
<li><span data-i18n="northeastLabel">北東</span>: <span id="northeastCoordinate"></span></li>
</ul></details>
</div>
<div id="estimate" class="note"></div>
<label id="mapNameLabel" for="mapName" data-i18n="mapNameRequired">Ti2で選ぶ地図名／AT5先頭文字（必須）</label>
<input id="mapName" placeholder="例: Map01" data-i18n-placeholder="mapNamePlaceholder" maxlength="32">
<div class="phone-help-row"><label for="copyTo" data-i18n="outputLabel">出力先フォルダー</label><button class="phone-only phone-help" type="button" data-phone-help="copyTo" data-help-label="outputLabel" aria-haspopup="dialog">?</button></div>
<div class="path-picker"><input id="copyTo" placeholder="例: F:\ShadedRelief" data-i18n-placeholder="outputPlaceholder" data-i18n-title="outputTip" title="SDカードに保存する場合は、カード直下の ShadedRelief フォルダーを指定してください。例：F:\ShadedRelief。PCに保存する場合は任意のフォルダーを指定できます。"><button id="browseOutput" type="button" data-i18n="browse">参照…</button></div>
<label for="backend" data-i18n="backendLabel">変換エンジン</label>
<select id="backend"><option value="native" data-i18n="nativeOption">内製Python</option><option value="imc">IMC</option><option value="seabathy" data-i18n="seabathyOption">SeaBathy</option></select>
<div id="phoneEngine" class="phone-only" data-i18n="nativeOption">内製Python</div>
<div id="seabathyPanel" class="actions" hidden><button id="seabathySettings" type="button" data-i18n="seabathySettings">SeaBathy設定</button><span id="seabathyStatus" class="note" data-i18n="checking">確認中…</span></div>
<dialog id="seabathyDialog">
<h2 data-i18n="seabathySettings">SeaBathy設定</h2>
<p class="note" data-i18n="seabathyDialogHelp">SeaBathyのprogramフォルダーにあるsat2at5.exeを指定してください。</p>
<label for="seabathyExe" data-i18n="seabathyPathLabel">sat2at5.exe の場所</label>
<div class="path-picker"><input id="seabathyExe" placeholder="C:\SeaBathy\program\sat2at5.exe"><button id="browseSeabathy" type="button" data-i18n="browse">参照…</button></div>
<p id="seabathyPathError" class="note warning"></p>
<div class="actions"><button id="cancelSeabathy" type="button" data-i18n="cancel">キャンセル</button><button id="saveSeabathy" type="button" class="primary" data-i18n="save">保存</button></div>
</dialog>
<div>
<p id="seaOnlyHelp" class="note" data-i18n="seabathyHelp">地図名は英字を含む24文字以内。同名地図の置換には確認が必要です。まずPC上のフォルダーへ出力してください。</p>
<label><input type="checkbox" id="viewAt5"> <span data-i18n="viewAt5">作成成功後にAT5 Map Viewerを開く</span></label>
</div>
<div id="imcPanel" class="actions" hidden><button id="imcSettings" type="button" data-i18n="imcSettings">IMC設定</button><span id="imcStatus" class="note" data-i18n="checking">確認中…</span></div>
<dialog id="imcDialog">
<h2 data-i18n="imcDialogTitle">IMCの場所を設定</h2>
<p class="note" data-i18n="imcHelp">「参照…」からInsightMapCreator.exeを選ぶか、エクスプローラーでコピーしたパスを貼り付けてください。Raster Mode設定はmapcreator.zip内のSample ZIPから自動取得するため、追加展開は不要です。設定はこのPCに保存され、「IMC設定」からいつでも変更できます。</p>
<label for="imcPath" data-i18n="imcPathLabel">InsightMapCreator.exeのパス</label>
<div class="path-picker"><input id="imcPath" placeholder="例: C:\Users\名前\Documents\AT5MapBuilder\IMC\InsightMapCreator.exe" data-i18n-placeholder="imcPathPlaceholder"><button id="browseImc" type="button" data-i18n="browse">参照…</button></div>
<p id="imcPathError" class="note warning"></p>
<div class="actions"><button id="cancelImc" type="button" data-i18n="cancel">キャンセル</button><button id="saveImc" type="button" class="primary" data-i18n="save">保存</button></div>
</dialog>
<div class="actions"><button id="openAt5Viewer" type="button" data-i18n="openAt5Viewer">既存AT5を開く（AT5 Map Viewer）</button></div>

<p id="buildNotes" class="note" data-i18n="buildNotes">生成条件：Min 1〜Max 8192 / Filter Alpha 0。容量1,000 MB・タイル数1,000枚は目安です。超えても警告のみで作成を続けます。名前を入力すると、AT5ファイル名の先頭と魚探の地図名に使われます。</p>
<details class="note"><summary data-i18n="legalSummary">出典・安全上の注意</summary><p data-i18n="legalBody">生成地図は正式な航海用海図ではありません。利用前に出典・地域ごとの利用条件と、機器上での表示を確認してください。ビルドで使った出典と注意事項はAT5と一緒に保存されます。</p></details>
<label id="commandLabel" for="command" data-i18n="commandLabel">PowerShellコマンド（編集できます）</label>
<textarea id="command" rows="4" spellcheck="false"></textarea>
<button id="runPowerShell" class="primary" data-i18n="runPowerShell">PowerShellで実行</button>
<button id="phoneBuild" class="phone-only primary" type="button" data-i18n="phoneBuild">地図を作成</button>
<p class="phone-only note" data-i18n="phoneBuildNote">画面の設定からバックグラウンドで実行し、ログ画面に結果を表示します。</p>
<div id="status" data-i18n="starting">起動しています…</div>
<p id="windowsOnlyNote" class="note" data-i18n="windowsOnly">本ツールはWindows専用です。実行状況と詳細はPowerShellで確認できます。</p>
</aside>
<div id="phoneMapTools" class="phone-only">
<button id="phoneSelectMode" type="button" aria-pressed="false">範囲選択: OFF</button><button id="phoneFit" type="button" data-i18n="phoneFit">選択範囲へ</button>
<p id="phoneRangeHint" class="note" aria-live="polite"></p></div>
<div id="map"></div>
<section id="phoneLogPanel" class="phone-only" aria-labelledby="phoneLogTitle">
<h2 id="phoneLogTitle" data-i18n="phoneLogTitle">実行ログ</h2><p id="phoneLogStatus" role="status"></p>
<small class="note" data-i18n="phoneLogTail">最新500行のログ</small><pre id="phoneLogText" tabindex="0"></pre><button id="phoneCopyLog" type="button" data-i18n="phoneCopyLog">ログをコピー</button><span id="phoneCopyStatus" class="note" role="status"></span>
</section>
</main>
<nav id="phoneTabs" class="phone-only" aria-label="View">
<button id="phoneMapTab" type="button" aria-controls="map" aria-pressed="true" data-i18n="phoneMapTab">地図</button>
<button id="phoneMenuTab" type="button" aria-controls="settingsPanel" aria-pressed="false" data-i18n="phoneMenuTab">メニュー</button>
<button id="phoneLogTab" type="button" aria-controls="phoneLogPanel" aria-pressed="false" data-i18n="phoneLogTab">ログ</button>
</nav>
<dialog id="phoneHelpDialog" aria-labelledby="phoneHelpTitle"><h2 id="phoneHelpTitle"></h2><p id="phoneHelpText"></p><button id="phoneHelpClose" type="button" data-i18n="phoneClose">閉じる</button></dialog>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
// 範囲入力と地図描画の連携を行うクライアント側処理。
// 翻訳を言語ごとに集約し、対応言語を増やす場合はここへ辞書を追加する。
const messages={
 ja:{title:'Lowrance魚群探知機用 AT5地図作成ツール',languageLabel:'Language',mapInstructions:'地図は通常ドラッグで移動できます。「範囲選択」をONにした間だけドラッグで範囲を囲めます。座標は「南 西 北 東」の順で入力します。最後に使った範囲は次回も保持されます。',selectOff:'範囲選択: OFF（ドラッグで地図移動）',selectOn:'範囲選択: ON（ドラッグで範囲指定）',baseMapLabel:'背景地図',lakeContours:'湖沼図（湖の等深線）を重ねる',lakeContoursTip:'このチェックボックスを入れると、湖沼図の等深線が作成する地図に含まれます。魚探上で湖沼図の等深線だけを個別に表示・非表示にはできません。海や未調査の湖沼の等深線は含まれません。カナダの地図ではマニトバ州が公開する調査済み湖沼の等深線を使用します。',zoomLabel:'出力ズームレベル',zoomTip:'ZLを1段上げると、地図の細かさ（地上解像度）は約2倍になります。同じ範囲で必要なタイル数・画像データ量は約4倍が目安です。完成容量は写真の内容や圧縮率で変わります。ブラウザーの表示倍率は変わりません。',mapAvailability:'湖沼図は国土地理院が公開する調査済み湖沼の範囲で利用できます。航空写真・湖沼図の取得範囲は地図上で確認してください。',bboxLabel:'範囲（南, 西, 北, 東）',bboxTip:'南, 西, 北, 東の順に入力し、Enterで地図上の選択範囲へ反映します。',mapNameLabel:'魚探で選ぶ地図名／AT5先頭文字（任意）',outputLabel:'出力先フォルダー',outputTip:'SDカードに保存する場合は、カード直下の ShadedRelief フォルダーを指定してください。PCに保存する場合は任意のフォルダーを指定できます。',browse:'参照…',imcSettings:'IMC設定',checking:'確認中…',imcDialogTitle:'IMCの場所を設定',imcHelp:'「参照…」からInsightMapCreator.exeを選ぶか、エクスプローラーでコピーしたパスを貼り付けてください。Raster Mode設定を自動取得するため、mapcreator.zip内のSample ZIPをIMC本体の近くに残してください（展開不要）。設定はこのPCに保存され、「IMC設定」からいつでも変更できます。',imcPathLabel:'InsightMapCreator.exeのパス',cancel:'キャンセル',save:'保存',buildNotes:'生成条件：Min 1〜Max 8192 / Filter Alpha 0。容量1,000 MB・タイル数1,000枚は目安です。超えても警告のみで作成を続けます。名前を入力すると、AT5ファイル名の先頭と魚探の地図名に使われます。',legalSummary:'出典・安全上の注意',legalBody:'生成地図は正式な航海用海図ではありません。利用前に出典・地域ごとの利用条件と、機器上での表示を確認してください。ビルドで使った出典と注意事項はAT5と一緒に保存されます。',commandLabel:'PowerShellコマンド（編集できます）',runPowerShell:'PowerShellで実行',starting:'起動しています…',windowsOnly:'本ツールはWindows専用です。画面表示は日本語・英語を選べます。ビルドスクリプトのターミナル出力は日本語です。',rangeInvalid:'範囲の数値が不正です。南 西 北 東の順に入力してください。',rangeUpdated:'範囲を更新しました。',estimate:(a,z,m,b)=>`範囲面積 約${a} km² / ZL${z}のAT5概算 約${m} MiB（${b} MB）。目安は1,000 MB以内。実サイズは地図の内容や圧縮率で変わります。`,imcValid:'IMC設定済み',imcMissing:'IMC設定を確認してください',imcUnset:'IMC未設定',rangeLoaded:'範囲を読み込みました。地図はドラッグで移動できます。',defaultRange:'既定の範囲を表示しています。',bboxError:'先に正しい範囲を指定してください。',outputMissing:'出力先パスを入力してください。',nameError:'AT5名の先頭文字は半角英数字とハイフンで入力してください。',commandError:'PowerShellコマンドを確認してください。',buildRunning:'Buildを実行中です。詳細はPowerShellで確認できます。',buildDone:'Buildが完了しました。PowerShellで結果を確認できます。',buildFailed:'Buildに失敗しました。PowerShellで詳細を確認してください。',buildEnded:'処理が終了しました。ログを確認してください。',imcPathRequired:'InsightMapCreator.exeのパスを入力してください。',imcChecking:'IMCと付属設定を確認しています…',imcSaved:'IMCの場所を保存しました。',rangeBad:'bboxは南・西・北・東の4数値で指定してください。'},
 en:{title:'AT5 Map Builder for Lowrance Fish Finders',languageLabel:'Language',mapInstructions:'Drag the map to move it. Turn on “Select area” to draw a map area by dragging. Enter coordinates in south, west, north, east order. The last area is restored next time.',selectOff:'Select area: OFF (drag to move map)',selectOn:'Select area: ON (drag to select area)',baseMapLabel:'Base map',lakeContours:'Overlay lake depth contours',lakeContoursTip:'When checked, lake depth contours from GSI (Japan) or surveyed Manitoba lakes (Canada) are included in the generated map. They are baked into the map and cannot be toggled independently on the fish finder. Sea contours and unsurveyed lakes are not included. Other map sources do not support this overlay.',zoomLabel:'Output zoom level',zoomTip:'Increasing ZL by one doubles ground detail (resolution). For the same area, tile count and image data are roughly four times larger. Final size depends on image content and compression. This does not change the browser zoom.',mapAvailability:'GSI lake maps are available only for surveyed lakes published by GSI. Check the map to see aerial imagery and lake-map coverage.',bboxLabel:'Area (south, west, north, east)',bboxTip:'Enter coordinates in south, west, north, east order. Press Enter to update the selected map area.',mapNameLabel:'Map name shown on the fish finder / AT5 filename prefix (optional)',outputLabel:'Output folder',outputTip:'For an SD card, select the ShadedRelief folder at the card root. You can choose any folder on your PC.',browse:'Browse...',imcSettings:'IMC settings',checking:'Checking...',imcDialogTitle:'Set IMC location',imcHelp:'Select InsightMapCreator.exe with Browse... or paste its path from File Explorer. Keep the Sample ZIP from mapcreator.zip near the IMC application (no extraction required). Raster Mode settings are read automatically. The setting is saved on this PC and can be changed here at any time.',imcPathLabel:'InsightMapCreator.exe path',cancel:'Cancel',save:'Save',buildNotes:'Build settings: Min 1 to Max 8192 / Filter Alpha 0. The 1,000 MB and 1,000 tile figures are guidelines; exceeding them shows a warning but does not stop the build. The name is used as the AT5 filename prefix and map name shown on the fish finder.',legalSummary:'Sources and safety',legalBody:'Generated maps are not official navigational charts. Check source credits, local terms, and the map display on your device before use. A source and safety notice is saved alongside the AT5 files.',commandLabel:'PowerShell command (editable)',runPowerShell:'Run in PowerShell',starting:'Starting...',windowsOnly:'This tool runs on Windows only. The UI is available in Japanese and English. Build script output in the terminal remains Japanese.',rangeInvalid:'Invalid area coordinates. Enter south, west, north, east.',rangeUpdated:'Area updated.',estimate:(a,z,m,b)=>`Area: about ${a} km² / Estimated AT5 size at ZL${z}: about ${m} MiB (${b} MB). Aim for 1,000 MB or less. Actual size varies with map content and compression.`,imcValid:'IMC configured',imcMissing:'Check IMC settings',imcUnset:'IMC not configured',rangeLoaded:'Area loaded. Drag the map to move it.',defaultRange:'Showing the default area.',bboxError:'Enter a valid area first.',outputMissing:'Enter an output folder.',nameError:'Use ASCII letters, numbers, and hyphens for the AT5 name prefix.',commandError:'Check the PowerShell command.',buildRunning:'Build is running. See PowerShell for details.',buildDone:'Build completed. Check the result in PowerShell.',buildFailed:'Build failed. See PowerShell for details.',buildEnded:'Process ended. Check the log.',imcPathRequired:'Enter the path to InsightMapCreator.exe.',imcChecking:'Checking IMC and its settings...',imcSaved:'IMC location saved.',rangeBad:'Enter four numeric coordinates in south, west, north, east order.'}
};
Object.assign(messages.ja,{seaBuildNotes:'生成条件：Min 1〜Max 8192。地図名は必須（英字を含む半角24文字以内）。まずPC内のフォルダーに出力してください。',backendLabel:'変換エンジン',nativeOption:'内製Python',seabathyOption:'SeaBathy',seabathyPathLabel:'sat2at5.exe の場所',viewAt5:'作成成功後にAT5 Map Viewerを開く',seabathyHelp:'地図名は英字を含む24文字以内。同名地図の置換には確認が必要です。まずPC上のフォルダーへ出力してください。',seabathyNameError:'地図名は英字を含む1〜24文字の半角英数字とハイフンで指定してください。',seabathyPathError:'sat2at5.exe のパスを指定してください。'});
Object.assign(messages.en,{seaBuildNotes:'Build settings: Min 1 to Max 8192. Chart name required (up to 24 ASCII characters with a letter). Export to a PC folder first.',backendLabel:'Conversion engine',nativeOption:'Native Python',seabathyOption:'SeaBathy',seabathyPathLabel:'sat2at5.exe path',viewAt5:'Open AT5 Map Viewer after successful build',seabathyHelp:'Use a chart name of up to 24 characters, including a letter. Replacing an existing chart requires confirmation. Write to a PC folder first.',seabathyNameError:'This backend requires a chart name of 1–24 ASCII letters, digits or hyphens, including at least one letter.',seabathyPathError:'Enter the path to sat2at5.exe.'});
Object.assign(messages.ja,{mapNameRequired:'魚探で選ぶ地図名／AT5先頭文字（必須）',seabathySettings:'SeaBathy設定',seabathyDialogHelp:'SeaBathyのprogramフォルダーにあるsat2at5.exeを指定してください。',seabathyValid:'SeaBathy設定済み',seabathyMissing:'SeaBathy未設定',seabathySaved:'SeaBathy設定を保存しました。',openAt5Viewer:'既存AT5を開く（AT5 Map Viewer）',viewerOpening:'AT5を読み込んでいます…',viewerOpened:'AT5 Map Viewerを開きました。',viewerCancelled:'AT5の選択をキャンセルしました。',viewerError:'AT5 Map Viewerを開けませんでした。'});
Object.assign(messages.en,{mapNameRequired:'Chart name / AT5 filename prefix (required)',seabathySettings:'SeaBathy settings',seabathyDialogHelp:'Select sat2at5.exe in the SeaBathy program folder.',seabathyValid:'SeaBathy configured',seabathyMissing:'SeaBathy not configured',seabathySaved:'SeaBathy settings saved.',openAt5Viewer:'Open existing AT5 (AT5 Map Viewer)',viewerOpening:'Reading AT5 files…',viewerOpened:'AT5 Map Viewer opened.',viewerCancelled:'AT5 selection cancelled.',viewerError:'Could not open AT5 Map Viewer.'});

Object.assign(messages.ja,{folderPickerError:'フォルダー選択画面を開けません',filePickerError:'ファイル選択画面を開けません',outputSaved:'出力先フォルダーを設定しました。',imcSetError:'IMCを設定できません',powershellError:'PowerShellを起動できません',mapNamePlaceholder:'例: Map01',outputPlaceholder:'例: F:\\ShadedRelief',imcPathPlaceholder:'例: C:\\Users\\Name\\Documents\\AT5MapBuilder\\IMC\\InsightMapCreator.exe'});
Object.assign(messages.en,{folderPickerError:'Could not open the folder picker.',filePickerError:'Could not open the file picker.',outputSaved:'Output folder set.',imcSetError:'Could not configure IMC.',powershellError:'Could not start PowerShell.',mapNamePlaceholder:'Example: Map01',outputPlaceholder:'Example: F:\\ShadedRelief',imcPathPlaceholder:'Example: C:\\Users\\Name\\Documents\\AT5MapBuilder\\IMC\\InsightMapCreator.exe'});
Object.assign(messages.ja,{centerCoordinateLabel:'魚探で確認する中心座標',coordinateFormatTip:'座標形式：DDM（度・小数分）／DMS（度・分・秒）',cornerCoordinatesLabel:'四隅の座標を表示',southwestLabel:'南西',southeastLabel:'南東',northwestLabel:'北西',northeastLabel:'北東'});
Object.assign(messages.en,{centerCoordinateLabel:'Center coordinates to check on the fish finder',coordinateFormatTip:'Coordinate format: DDM (degrees and decimal minutes) / DMS (degrees, minutes and seconds)',cornerCoordinatesLabel:'Show corner coordinates',southwestLabel:'Southwest',southeastLabel:'Southeast',northwestLabel:'Northwest',northeastLabel:'Northeast'});
Object.assign(messages.ja,{testModeNotice:"実機テストモード：背景地図の切替でテスト初期値を設定します。各項目は編集可能です。通常設定には保存しません。F8キーで案内を隠すと、地図名以外のテスト初期値の自動入力を停止します。もう一度F8で再開します。"});
Object.assign(messages.en,{testModeNotice:"Device test mode: switching maps loads test defaults. All fields remain editable. Normal settings are not changed. Press F8 to hide this notice and suspend test presets except map names. Press F8 again to resume."});
Object.assign(messages.ja,{
 imcExecutableMissing:'指定されたInsightMapCreator.exeが見つかりません。パスを確認してください。',
 imcSampleMissing:'Sample ZIPもIMC_Sampleフォルダーも見つかりません。元のmapcreator.zipに含まれるSample ZIPをIMC本体の近くに置いてください（展開不要）。',
 imcSampleInvalid:'Sampleは見つかりましたが、利用できるRaster Mode設定がありません。元のSample ZIPを確認し、詳細は起動元ターミナルを確認してください。',
 imcSearchedPaths:'確認した場所:',imcFoundPaths:'見つかったSample:',imcTargetPath:'指定されたパス:',
 imcUnexpected:'IMCを設定できません。詳細は起動元ターミナルを確認してください。',
 imcPickerFailed:'ファイル選択画面を開けません。詳細は起動元ターミナルを確認してください。',
 imcCommunicationFailed:'ローカルサーバーとの通信に失敗しました。起動元ターミナルを確認してください。'
});
Object.assign(messages.en,{
 imcExecutableMissing:'InsightMapCreator.exe was not found. Check the selected path.',
 imcSampleMissing:'Neither the Sample ZIP nor the IMC_Sample folder was found. Keep the Sample ZIP from the original mapcreator.zip near the IMC application (no extraction required).',
 imcSampleInvalid:'Samples were found, but no usable Raster Mode configuration was found. Check the original Sample ZIP and the launcher terminal for details.',
 imcSearchedPaths:'Searched locations:',imcFoundPaths:'Samples found:',imcTargetPath:'Selected path:',
 imcUnexpected:'Could not configure IMC. Check the launcher terminal for details.',
 imcPickerFailed:'Could not open the file picker. Check the launcher terminal for details.',
 imcCommunicationFailed:'Could not communicate with the local server. Check the launcher terminal.'
});
let imcMessage=null;
function renderImcMessage(){
 if(!imcMessage){imcPathError.textContent='';return}
 const {key,paths}=imcMessage;
 const pathLabel={imcExecutableMissing:'imcTargetPath',imcSampleMissing:'imcSearchedPaths',imcSampleInvalid:'imcFoundPaths'}[key];
 imcPathError.textContent=t(key)+(pathLabel&&paths.length?'\n'+t(pathLabel)+'\n'+paths.join('\n'):'');
}
function setImcMessage(key=null,paths=[]){imcMessage=key?{key,paths}:null;renderImcMessage()}
function showImcResponseError(response,fallback){
 const known=['imcExecutableMissing','imcSampleMissing','imcSampleInvalid'];
 const key=known.includes(response.errorKey)?response.errorKey:fallback;
 setImcMessage(key,Array.isArray(response.paths)?response.paths:[]);
}
let language=__DEFAULT_LANGUAGE_JSON__;
let languageExplicit=false;
let newerVersion=null;
let updateInProgress=false;
function renderVersionNotice(){
 const el=document.getElementById('versionNotice');
 el.hidden=!newerVersion;
 document.getElementById('versionUpdate').disabled=!newerVersion||updateInProgress;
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
// Windowsでは従来の右上の版番号をクリック。Androidは専用の通知行へ差し替える。
function openPackageUpdate(){
 if(!newerVersion||updateInProgress)return;
 if(running||buildSubmitting||phoneLogData?.running){alert(language==='ja'?'地図作成が終わってから更新してください。':'Wait until map creation finishes.');return;}
 document.getElementById('updateConfirmTitle').textContent=language==='ja'?'アプリの更新':'App update';
 document.getElementById('updateConfirmText').textContent=language==='ja'?'v'+newerVersion+' に更新しますか？ インストーラーをダウンロードし、起動します。':'Update to v'+newerVersion+'? Download and open the installer.';
 document.getElementById('updateConfirmCancel').textContent=language==='ja'?'キャンセル':'Cancel';
 document.getElementById('updateConfirmDialog').showModal();
}
async function requestPackageUpdate(){
 const dialog=document.getElementById('updateConfirmDialog');
 if(!dialog.open)return;
 dialog.close();
 if(!newerVersion||updateInProgress)return;
 if(running||buildSubmitting||phoneLogData?.running){alert(language==='ja'?'地図作成が終わってから更新してください。':'Wait until map creation finishes.');return;}
 updateInProgress=true;
 const button=document.getElementById('versionUpdate');
 button.disabled=true;
 const notice=document.getElementById('versionNotice');
 notice.textContent=language==='ja'?'ダウンロード中…':'Downloading…';
 try {
  const response=await fetch('/package-update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:newerVersion})});
  const result=await response.json();
  if(!response.ok)throw Error(result.error||'Update failed');
  notice.textContent=language==='ja'?'インストーラーを起動しました':'Installer opened';
 }catch(e){
  updateInProgress=false;renderVersionNotice();
  alert((language==='ja'?'更新できませんでした。再度お試しください。\n':'Update failed. Please try again.\n')+e.message);
 }
}
document.getElementById('versionUpdate').onclick=openPackageUpdate;
document.getElementById('updateConfirmCancel').onclick=()=>document.getElementById('updateConfirmDialog').close();
document.getElementById('updateConfirmOK').onclick=requestPackageUpdate;
messages.ja.mapCountryLabel='国・地域';
messages.en.mapCountryLabel='Country / region';
const languageBox=document.getElementById('language');
const coordinateFormatBox=document.getElementById('coordinateFormat');
function t(key,...args){const value=messages[language]?.[key]??messages.en[key]??key;return typeof value==='function'?value(...args):value}
Object.assign(messages.ja,{phoneMapTab:'地図',phoneMenuTab:'メニュー',phoneLogTab:'ログ',phoneFit:'選択範囲へ',phoneSelectOff:'範囲選択: OFF',phoneSelectOn:'範囲選択: ON',phonePanHint:'指で移動・ピンチで拡大縮小',phoneSelectHint:'指1本で囲んで範囲指定。地図移動は選択をOFFに。',phoneApplyBox:'地図に反映',phoneHelp:'説明',phoneClose:'閉じる',phoneBuild:'地図を作成',phoneBuildNote:'設定からバックグラウンド実行し、ログ画面に結果を表示します（変換処理は現在のPC上で実行）。',phoneLogTitle:'実行ログ',phoneCopyLog:'ログをコピー',phoneCopied:'コピーしました。',phoneCopyFailed:'コピーできませんでした。ログを長押しして選択してください。',phoneNoLog:'実行ログはまだありません。',phoneTerminalLog:'PCのPowerShellで開始した処理の詳細は、そのターミナルをご確認ください。',phoneBuildRunning:'変換処理を実行中…',phoneBuildDone:'地図作成が完了しました。',phoneBuildFailed:'地図作成に失敗しました。ログを確認してください。',phoneBuildEnded:'処理が終了しました。',phoneLogTail:'最新のログ（最大500行）',phoneConnecting:'実行ログの通信に失敗しました。再接続しています…'});
Object.assign(messages.en,{phoneMapTab:'Map',phoneMenuTab:'Menu',phoneLogTab:'Log',phoneFit:'Fit selected area',phoneSelectOff:'Select area: OFF',phoneSelectOn:'Select area: ON',phonePanHint:'Drag to pan · Pinch to zoom',phoneSelectHint:'Drag with one finger to select. Turn selection off to pan.',phoneApplyBox:'Apply to map',phoneHelp:'Help',phoneClose:'Close',phoneBuild:'Build map',phoneBuildNote:'Runs in the background from the form settings; see the Log view (conversion currently runs on the host PC).',phoneLogTitle:'Build log',phoneCopyLog:'Copy log',phoneCopied:'Copied.',phoneCopyFailed:'Unable to copy. Long press the log to select text.',phoneNoLog:'No build log yet.',phoneTerminalLog:'This build was started in the PC PowerShell; check that terminal for details.',phoneBuildRunning:'Building map…',phoneBuildDone:'Build completed.',phoneBuildFailed:'Build failed. Check the log.',phoneBuildEnded:'Process ended.',phoneLogTail:'Recent log (up to 500 lines)',phoneConnecting:'Unable to retrieve build log. Reconnecting…'});
Object.assign(messages.ja,{localFolderLabel:'航空写真フォルダー',localCreditLabel:'航空写真の出典（任意）',scanLocal:'読み込み・プレビュー',fitLocal:'航空写真全体を表示',localTileError:'一部の画像を表示できません。フォルダーを再読み込みしてください。',localScan:'GeoTIFFを確認中…',localRequired:'フォルダーを指定し、読み込み・プレビューを実行してください。',localConfirm:'画像の変換・使用に必要な権利を確認しましたか？\n欠落・透明部分は黒背景になります（実機未検証）。',localFailed:'航空写真を読み込めませんでした。'});
Object.assign(messages.en,{localFolderLabel:'Aerial imagery folder',localCreditLabel:'Imagery attribution (optional)',scanLocal:'Load and preview',fitLocal:'Fit all imagery',localTileError:'Some imagery could not be displayed. Reload the folder.',localScan:'Reading GeoTIFF metadata…',localRequired:'Select a folder and load its preview first.',localConfirm:'Have you confirmed the rights to convert and use these images?\nMissing/transparent areas will be black (device unverified).',localFailed:'Unable to load local imagery.'});
function applyLanguage(){renderVersionNotice();document.documentElement.lang=language;document.title=t('title');document.querySelectorAll('[data-i18n]').forEach(el=>el.textContent=t(el.dataset.i18n));document.querySelectorAll('[data-i18n-title]').forEach(el=>el.title=t(el.dataset.i18nTitle));document.querySelectorAll('[data-i18n-placeholder]').forEach(el=>el.placeholder=t(el.dataset.i18nPlaceholder));for(const option of baseMapBox.options)option.textContent=localized(providerMaps[option.value].ui_label);for(const option of mapCountryBox.options)option.textContent=localized(providers.regions[option.value].ui_label);languageBox.value=language;coordinateFormatBox.setAttribute('aria-label',t('coordinateFormatTip'));refreshMapLayers();updateCoordinateReadout();updateEstimate();renderImcMessage();renderPhoneText();}
const pythonExecutable = __PYTHON_EXECUTABLE_JSON__;
const toolRoot = __TOOL_ROOT_JSON__;
const commandBox = document.getElementById('command');
const map=L.map('map');
const testMode=__TEST_MODE_JSON__;
const testModeBanner=testMode?document.getElementById('testModeBanner'):null;
const providers=__PROVIDER_CONFIG_JSON__;
const providerMaps=providers.maps;
if(testMode){
 messages.ja.mapInstructions=messages.ja.mapInstructions.replace('最後に使った範囲は次回も保持されます。','');
 messages.en.mapInstructions=messages.en.mapInstructions.replace('The last area is restored next time.','');
 // 撮影時は案内と地図切替時のテスト初期値適用を停止する。現在の値と設定分離は維持。
 document.addEventListener('keydown',e=>{
  if(e.key!=='F8'||e.isComposing||e.ctrlKey||e.altKey||e.shiftKey||e.metaKey)return;
  e.preventDefault();
  if(!e.repeat)testModeBanner.hidden=!testModeBanner.hidden;
 });
}
function selectedSource(s=baseMapBox.value){return providerMaps[s]||providerMaps.standard}
function selectedRegion(s=baseMapBox.value){return providers.regions[selectedSource(s).region]}
function localized(values){return values?.[language]??values?.en??''}
function withinBounds(a,b){return a[0]>=b[0]&&a[1]>=b[1]&&a[2]<=b[2]&&a[3]<=b[3]}
function plausibleArea(s,a){return withinBounds(a,selectedRegion(s).bounds)}
function supportsContours(s){return Boolean(selectedSource(s).overlay)}
const baseMapBox=document.getElementById('baseMap');
const mapCountryBox=document.getElementById('mapCountry');
const lakeContoursBox=document.getElementById('lakeContours');
const mapZoomBox=document.getElementById('mapZoom');
let previewLayers=[], previewRegion=null;
const localFolder=document.getElementById('localFolder'),localCredit=document.getElementById('localCredit');
const localInfo=document.getElementById('localInfo');
let localPreview=null, localScanVersion=0;
function localSelected(){return baseMapBox.value==='local_imagery'}
function renderLocalInfo(){
 const fitButton=document.getElementById('fitLocal');fitButton.hidden=!localPreview;fitButton.disabled=!localPreview;
 if(!localPreview){localInfo.textContent=t('localRequired');return;}
 const d=localPreview;
 localInfo.textContent=(language==='ja'?'画像 '+d.files+' 枚 / ':'Images: '+d.files+' / ')+d.crs.join(', ')+' / '+d.resolutions.map(r=>r.join(' × ')).join(', ')+(language==='ja'?'（元CRS単位）':' (source CRS units)');
}
function fitLocalImagery(){
 if(!localSelected()||!localPreview)return;
 const b=localPreview.bounds;
 const fit=()=>{map.invalidateSize({animate:false});map.fitBounds([[b[0],b[1]],[b[2],b[3]]],{padding:[12,12],animate:false})};
 if(phoneIsActive()){showPhoneView('map');requestAnimationFrame(fit);}
 else fit();
}
async function loadLocal(fit=true){
 const folder=localFolder.value.trim();
 if(!folder){localInfo.textContent=t('localRequired');return;}
 const seq=++localScanVersion;
 localPreview=null;updateCommand();refreshMapLayers();
 localInfo.textContent=t('localScan');
 try{
  const r=await fetch('/local-imagery-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({folder})});
  const d=await r.json();
  if(seq!==localScanVersion||folder!==localFolder.value.trim())return;
  if(!r.ok||!d.bounds)throw Error(d.error||t('localFailed'));
  localPreview=d;renderLocalInfo();refreshMapLayers();
  if(localSelected()&&(fit||!bbox||!localIntersects(bbox,d.bounds))){
   setBox(d.initial_bbox,true,false);fitLocalImagery();
  }
  else {updateCommand();persist();}
 }catch(e){if(seq===localScanVersion){localPreview=null;localInfo.textContent=t('localFailed')+' '+String(e);updateCommand();}}
}
function localIntersects(a,b){return a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1]}
localFolder.oninput=()=>{++localScanVersion;localPreview=null;renderLocalInfo();refreshMapLayers();updateCommand()};
localCredit.oninput=()=>updateCommand();
document.getElementById('scanLocal').onclick=()=>loadLocal();
document.getElementById('fitLocal').onclick=fitLocalImagery;
document.getElementById('browseLocal').onclick=async()=>{
 try{const r=await fetch('/select-imagery-dir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialDir:localFolder.value.trim()})});
 const d=await r.json();if(!r.ok)throw Error(d.error);if(d.path){localFolder.value=d.path;await loadLocal();}}
 catch(e){localInfo.textContent=t('localFailed')+' '+String(e)}
};
function addPreview(spec){
 const layer=spec.kind==='wms'?L.tileLayer.wms(spec.url,spec.options):L.tileLayer(spec.url,spec.options);
 if(spec.kind==='arcgis_export'){
  // Pythonのtile_urlと同じWeb Mercatorタイル範囲を使用。
  layer.getTileUrl=({x,y,z})=>{
   const half=Math.PI*6378137,step=2*half/2**z;
   const bbox=[-half+x*step,half-(y+1)*step,-half+(x+1)*step,half-y*step];
   const query=new URLSearchParams({bbox:bbox.map(v=>v.toFixed(9)).join(','),bboxSR:'3857',imageSR:'3857',size:'256,256',format:'png32',transparent:'false',f:'image'});
   return spec.url+'?'+query.toString();
  };
 }
 previewLayers.push(layer.addTo(map));
}
function refreshMapLayers(){
 for(const layer of previewLayers)map.removeLayer(layer);
 previewLayers=[];
 const info=selectedSource();
 document.getElementById('localImageryPanel').hidden=!localSelected();
 previewRegion=info.region;
 // 国・地域は背景地図から導出し、保存設定との二重管理を避ける。
 mapCountryBox.value=info.region;
 lakeContoursBox.disabled=!supportsContours(baseMapBox.value);
 const availability=document.getElementById('mapAvailability');
 availability.textContent=info.availability?localized(info.availability):t('mapAvailability');
 if(lakeContoursBox.disabled)lakeContoursBox.checked=false;
 const maxZoom=info.max_zoom??18;
 for(const option of mapZoomBox.options)option.disabled=Number(option.value)>maxZoom;
 if(Number(mapZoomBox.value)>maxZoom)mapZoomBox.value=String(maxZoom);
 mapZoomBox.title=t('zoomTip')+localized(info.ui_zoom_tip);
 if(localSelected()){
  if(localPreview){
   const d=localPreview,b=d.bounds;
   const layer=L.tileLayer(d.tile_url,{bounds:[[b[0],b[1]],[b[2],b[3]]],noWrap:true,minZoom:0,maxZoom:19,maxNativeZoom:19,keepBuffer:1});
   layer.on('tileerror',()=>{if(localSelected()&&localPreview===d)localInfo.textContent=t('localTileError')});
   previewLayers.push(layer.addTo(map));
  }
  renderLocalInfo();
 }else for(const spec of info.preview)addPreview(spec);
 if(lakeContoursBox.checked){
  const specs=providers.overlays[info.overlay];
  for(const spec of specs)addPreview(spec);
  const previewMax=Math.min(...specs.map(spec=>spec.options.maxZoom??18));
  if(map.getZoom()>previewMax)map.setZoom(previewMax,{animate:false});
 }
}
let rect=null, dragStart=null, dragEnd=null, bbox=null, running=false, selectMode=false;
const box=document.getElementById('bbox'), copyTo=document.getElementById('copyTo'), mapName=document.getElementById('mapName');
// 画面幅のみで電話レイアウトを選び、開発者ツールでの回転・リサイズにも対応。
const phoneMedia=typeof window!=='undefined'&&window.matchMedia?window.matchMedia('(max-width:600px), (max-width:1100px) and (max-height:600px) and (orientation:landscape)'):null;
const phoneIsActive=()=>Boolean(phoneMedia?.matches);
let phoneView='map',buildSubmitting=false,phoneLaunchError=false,phoneLogData={running:false,log:'',resultKey:'',logMode:''};
const phoneEl=id=>document.getElementById(id);
function renderPhoneText(){
 phoneEl('phoneSelectMode').textContent=t(selectMode?'phoneSelectOn':'phoneSelectOff');
 phoneEl('phoneRangeHint').textContent=t(selectMode?'phoneSelectHint':'phonePanHint');
 for(const button of document.querySelectorAll('[data-phone-help]'))button.setAttribute('aria-label',t('phoneHelp')+': '+t(button.dataset.helpLabel));
 renderPhoneLog();
 // 言語切り替え時に選択状態を既定文言に戻さない。
 phoneEl('selectMode').textContent=t(selectMode?'selectOn':'selectOff');
}
function renderPhoneLog(data){
 if(data)phoneLogData=data;
 const j=phoneLogData,log=phoneEl('phoneLogText'),statusEl=phoneEl('phoneLogStatus');
 const key=j.running?'phoneBuildRunning':({buildDone:'phoneBuildDone',buildFailed:'phoneBuildFailed',buildEnded:'phoneBuildEnded'}[j.resultKey]||'phoneNoLog');
 statusEl.textContent=t(key);
 const next=j.log||(j.logMode==='terminal'?t('phoneTerminalLog'):t('phoneNoLog'));
 if(log.textContent!==next){
  const follow=!log.textContent||log.scrollHeight-log.scrollTop-log.clientHeight<60;
  log.textContent=next;if(follow)log.scrollTop=log.scrollHeight;
 }
 phoneEl('phoneBuild').disabled=Boolean(j.running||running||buildSubmitting);
 statusEl.classList.toggle('log-error',j.resultKey==='buildFailed');
 phoneEl('phoneCopyLog').disabled=!j.log;
}
function showPhoneView(next,refresh=true){
 if(!['map','menu','log'].includes(next))return;
 if(next!=='map')cancelTouchRange();
 phoneView=next;
 if(!phoneIsActive()||!document.body)return;
 document.body.dataset.phoneView=next;
 for(const [key,id] of [['map','phoneMapTab'],['menu','phoneMenuTab'],['log','phoneLogTab']])
  phoneEl(id).setAttribute('aria-pressed',String(key===next));
 if(next==='map')requestAnimationFrame(()=>map.invalidateSize({animate:false}));
 else if(next==='log'&&refresh)refreshPhoneLog();
}
function applyPhoneLayout(){
 if(!document.body)return;
 if(phoneIsActive()){
  showPhoneView(phoneView);
  if(imcDialog.open)imcDialog.close();
  if(seabathyDialog.open)seabathyDialog.close();
 }
 else{delete document.body.dataset.phoneView;if(phoneEl('phoneHelpDialog').open)phoneEl('phoneHelpDialog').close();}
 refreshBackend();
 updateSelectionMode();
 requestAnimationFrame(()=>{map.invalidateSize({animate:false});if(bbox&&phoneIsActive())map.fitBounds([[bbox[0],bbox[1]],[bbox[2],bbox[3]]],{padding:[12,12],animate:false});});
}
async function refreshPhoneLog(){
 if(phoneLaunchError)return;
 try{const r=await fetch('/log',{cache:'no-store'});if(!r.ok)throw Error(r.status);renderPhoneLog(await r.json())}
 catch(e){phoneEl('phoneLogStatus').textContent=t('phoneConnecting');}
}
phoneEl('phoneMapTab').onclick=()=>showPhoneView('map');
phoneEl('phoneMenuTab').onclick=()=>showPhoneView('menu');
phoneEl('phoneLogTab').onclick=()=>showPhoneView('log');
phoneEl('phoneFit').onclick=()=>{if(bbox)map.fitBounds([[bbox[0],bbox[1]],[bbox[2],bbox[3]]],{padding:[12,12],animate:false})};
phoneEl('phoneApplyBox').onclick=()=>{
 const a=parseBox(box.value),err=phoneEl('phoneBoxError');
 if(!valid(a)){err.textContent=t('rangeInvalid');err.hidden=false;return}
 err.hidden=true;setBox(a,true,true);showPhoneView('map');
};
for(const button of document.querySelectorAll('[data-phone-help]'))button.onclick=()=>{
 const source=phoneEl(button.dataset.phoneHelp);
 phoneEl('phoneHelpTitle').textContent=t(button.dataset.helpLabel);
 phoneEl('phoneHelpText').textContent=source.title;
 phoneEl('phoneHelpDialog').showModal();
};
phoneEl('phoneHelpClose').onclick=()=>phoneEl('phoneHelpDialog').close();
phoneEl('phoneCopyLog').onclick=async()=>{
 try{await navigator.clipboard.writeText(phoneLogData.log);phoneEl('phoneCopyStatus').textContent=t('phoneCopied')}
 catch(e){phoneEl('phoneCopyStatus').textContent=t('phoneCopyFailed')}
};
const imcDialog=document.getElementById('imcDialog'), imcPath=document.getElementById('imcPath');
const imcStatus=document.getElementById('imcStatus'), imcPathError=document.getElementById('imcPathError');
let imcExePath='', imcTemplatePath='', imcConfigured=false;
const backendBox=document.getElementById('backend'), seabathyExeBox=document.getElementById('seabathyExe');
// 電話では内製のみ。PCの選択値自体は変更せず、リサイズで復元できるようにする。
function seaSelected(){return !phoneIsActive()&&backendBox.value==='seabathy'}
function nativeSelected(){return phoneIsActive()||backendBox.value==='native'}
function namedBackend(){return seaSelected()||nativeSelected()}
function seaNameValid(name){return /^[A-Za-z0-9-]{1,24}$/.test(name)&&/[A-Za-z]/.test(name)}
let seabathyExePath='', seabathyConfigured=false;
const seabathyDialog=document.getElementById('seabathyDialog'), seabathyStatus=document.getElementById('seabathyStatus'), seabathyPathError=document.getElementById('seabathyPathError');
function seaExe(){return seabathyExePath}
function refreshSeaStatus(){seabathyStatus.dataset.i18n=seabathyConfigured?'seabathyValid':'seabathyMissing';seabathyStatus.textContent=t(seabathyStatus.dataset.i18n)}
function showSeabathySettings(){seabathyExeBox.value=seaExe();seabathyPathError.textContent='';seabathyDialog.showModal()}

// 選択した変換エンジンに必要な設定だけを表示する。
function refreshBackend(){
 const named=namedBackend();
 document.getElementById('imcPanel').hidden=named;
 document.getElementById('seabathyPanel').hidden=!seaSelected();
 const nameLabel=document.getElementById('mapNameLabel');nameLabel.dataset.i18n=named?'mapNameRequired':'mapNameLabel';nameLabel.textContent=t(nameLabel.dataset.i18n);
 document.getElementById('seaOnlyHelp').hidden=!named;
 const note=document.getElementById('buildNotes');
 if(note){
  note.dataset.i18n=named?'seaBuildNotes':'buildNotes';
  note.textContent=t(note.dataset.i18n);
 }
}
backendBox.onchange=()=>{refreshBackend();updateCommand();persist();if(!namedBackend()&&!imcConfigured)document.getElementById('imcSettings').onclick();if(seaSelected()&&!seabathyConfigured)showSeabathySettings()};
document.getElementById('viewAt5').onchange=()=>{updateCommand();persist()};
document.getElementById('seabathySettings').onclick=showSeabathySettings;
document.getElementById('cancelSeabathy').onclick=()=>seabathyDialog.close();
document.getElementById('browseSeabathy').onclick=async()=>{
 try{const r=await fetch('/select-imc-exe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialPath:seabathyExeBox.value.trim()||seaExe(),backend:'seabathy'})});const j=await r.json();if(!r.ok)throw Error(j.error);if(j.path){seabathyExeBox.value=j.path;seabathyPathError.textContent=''}}
 catch(e){seabathyPathError.textContent=t('filePickerError')+' '+String(e)}
};
document.getElementById('saveSeabathy').onclick=async()=>{
 const button=document.getElementById('saveSeabathy');button.disabled=true;
 try{await saveQueue;const r=await fetch('/seabathy-settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({seabathyExe:seabathyExeBox.value.trim()})});const j=await r.json();if(!r.ok)throw Error(j.error);seabathyExePath=j.seabathyExe;seabathyConfigured=true;refreshSeaStatus();seabathyDialog.close();updateCommand();await persist();status(t('seabathySaved'))}
 catch(e){seabathyPathError.textContent=t('seabathyPathError')+' '+String(e)}
 finally{button.disabled=false}
};
document.getElementById('openAt5Viewer').onclick=async()=>{
 const button=document.getElementById('openAt5Viewer');button.disabled=true;status(t('viewerOpening'));
 try{const r=await fetch('/open-at5-viewer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialPath:copyTo.value.trim()})});const j=await r.json();if(!r.ok)throw Error(j.error);status(j.cancelled?t('viewerCancelled'):t('viewerOpened'))}
 catch(e){status(t('viewerError')+' '+String(e),true,true)}
 finally{button.disabled=false}
};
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
function setBox(a,save=true,fitMap=false,fitMaxZoom=undefined){
 if(!valid(a)){status(t('rangeInvalid'));return}
 bbox=a.map(Number); box.value=bbox.map(x=>x.toFixed(6)).join(', ');
 status(t('rangeUpdated'));
 const bounds=[[bbox[0],bbox[1]],[bbox[2],bbox[3]]];
 if(rect)rect.setBounds(bounds);else rect=L.rectangle(bounds,{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map);
 if(fitMap)map.fitBounds(bounds,{padding:[12,12],animate:false,...(fitMaxZoom===undefined?{}:{maxZoom:fitMaxZoom})}); updateCoordinateReadout(); updateCommand(); updateEstimate();
 if(save) persist();
}
function parseBox(s){const parts=s.trim().split(/[\s,，]+/).filter(Boolean);if(parts.length!==4)return [];return parts.map(Number)}
function status(s,force=false,error=false){if(running&&!force)return;const el=document.getElementById('status');el.textContent=s;el.classList.toggle('error',error)}
function outputTag(a){return a.map(x=>(x<0?'m':'p')+String(Math.round(Math.abs(x)*1000000)).padStart(9,'0')).join('-')}
function outputDirectory(a){
 const source=(localSelected()&&localPreview?"local-"+localPreview.signature.slice(0,12):baseMapBox.value)+(lakeContoursBox.checked?'-lake':'')+'-z'+mapZoomBox.value;
 return (testMode?'map-test-ui-':'map-ui-')+source+'-'+outputTag(a);
}
function areaKm2(a){const r=6371,rad=Math.PI/180;return r*r*(a[3]-a[1])*rad*(Math.sin(a[2]*rad)-Math.sin(a[0]*rad))}
// 試験済み範囲の実測値を基準に、面積比で容量を概算する。
function updateEstimate(){
 if(!bbox)return;
 const reference=areaKm2([35.140,139.130,35.330,139.590]);
 const zoom=Number(mapZoomBox.value);
 const zoomFactor=4**(zoom-15);
 const mib=Math.round(870*areaKm2(bbox)/reference*zoomFactor), mb=Math.round(mib*1.048576);
 const el=document.getElementById('estimate');
 const region=selectedRegion();
 const warning=region.warning_bounds&&!withinBounds(bbox,region.warning_bounds);
 el.className='note '+(warning||mb>1000?'warning':'good');
 el.textContent=t('estimate',Math.round(areaKm2(bbox)),zoom,mib,mb)+(warning?' '+localized(region.warning):'');
}
// 現在の入力値からPowerShellコマンド欄を再生成する。
let generatedCommand="";
function updateCommand(){
 const a=parseBox(box.value),dest=copyTo.value.trim(),name=mapName.value.trim();
 const desktopNative=backendBox.value==='native',desktopSea=backendBox.value==='seabathy',desktopNamed=desktopNative||desktopSea;
 if((localSelected()&&(!localPreview||!localIntersects(a,localPreview.bounds)))||!valid(a)||!dest||(desktopSea&&!seabathyConfigured)||(desktopNamed?(!seaNameValid(name)):!imcConfigured)){commandBox.value='';generatedCommand='';return}
 const q=v=>"'"+String(v).replace(/'/g,"''")+"'";
 const args=[pythonExecutable,toolRoot.replace(/\\/g,'/')+'/build_at5_map.py',
  '--bbox',...a.map(v=>String(Number(v).toFixed(6))),
  ...(desktopNative?['--backend','native']:desktopSea?['--backend','seabathy','--seabathy-exe',seaExe()]:['--backend','imc','--imc-exe',imcExePath,'--template-sap',imcTemplatePath]),
  ...(localSelected()?['--local-imagery',localFolder.value.trim(),...(localCredit.value.trim()?['--imagery-credit',localCredit.value.trim()]:[])]:['--base-map',baseMapBox.value]),'--zoom',mapZoomBox.value,
  '--output-dir',outputDirectory(a),
  '--min-resolution','1','--max-resolution','8192','--filter-alpha','0','--copy-to',dest];
 if(document.getElementById('viewAt5').checked)args.push('--view-at5');
 if(lakeContoursBox.checked)args.push('--lake-contours');
 if(name)args.push('--at5-prefix',name);
 generatedCommand=commandBox.value="Set-Location -LiteralPath "+q(toolRoot)+"; & "+args.map(q).join(' ')+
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
 const body=JSON.stringify({bbox,copyTo:copyTo.value.trim(),at5Prefix:mapName.value.trim(),...(phoneIsActive()?{}:{imcExe:imcExePath,templateSap:imcTemplatePath,backend:backendBox.value,seabathyExe:seaExe()}),baseMap:baseMapBox.value,localFolder:localFolder.value.trim(),localCredit:localCredit.value.trim(),zoom:Number(mapZoomBox.value),lakeContours:lakeContoursBox.checked,viewAt5:document.getElementById('viewAt5').checked===true,language,languageExplicit,coordinateFormat:coordinateFormatBox.value});
 saveQueue=saveQueue.then(async()=>{const r=await fetch('/state',{method:'POST',headers:{'Content-Type':'application/json'},body});if(!r.ok){const j=await r.json();status(j.error||String(r.status),true,true);return false}return true}).catch(e=>{status(connectionError(e),true,true);return false});
 return saveQueue;
}
coordinateFormatBox.onchange=()=>{updateCoordinateReadout();persist()};
languageBox.onchange=async()=>{languageExplicit=true;language=languageBox.value==='ja'?'ja':'en';applyLanguage();status(t('rangeUpdated'));await persist()};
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
// 背景地図の並び順は変更せず、指定された国の先頭項目を選択する。
mapCountryBox.onchange=()=>{
 const first=Array.from(baseMapBox.options).find(option=>providerMaps[option.value].region===mapCountryBox.value);
 if(!first||baseMapBox.value===first.value)return;
 baseMapBox.value=first.value;
 baseMapBox.onchange();
};
baseMapBox.onchange=()=>{
 // 国・地域の矩形が重なる場合も、別地域への切替では初期範囲へ移動する。
 const regionChanged=previewRegion!==null&&previewRegion!==selectedSource().region;
 // 撮影用に案内を隠しても、異なる背景地図によるAT5の上書きを防ぐ。
 const preset=testMode?selectedSource().test_preset:null;
 if(preset)mapName.value=preset.at5Prefix;
 if(preset&&!testModeBanner.hidden){
  mapZoomBox.value=String(preset.zoom);
  lakeContoursBox.checked=preset.lakeContours;
  refreshMapLayers();
  setBox(preset.bbox,true,true,preset.zoom);
  return;
 }
 if(!supportsContours(baseMapBox.value))lakeContoursBox.checked=false;
 refreshMapLayers();
 if(localSelected()){
  if(localPreview){setBox(localPreview.initial_bbox,true,false);fitLocalImagery();}
  else if(localFolder.value.trim())loadLocal();
  updateCommand();return;
 }
 if(bbox&&(regionChanged||!plausibleArea(baseMapBox.value,bbox))){
  const region=selectedRegion();
  setBox(region.default_bbox,true,true);status(localized(region.reset),true);
 }else if(bbox){map.invalidateSize(true);map.fitBounds([[bbox[0],bbox[1]],[bbox[2],bbox[3]]],{padding:[12,12]})}
 updateCommand();updateEstimate();persist()
};
lakeContoursBox.onchange=()=>{refreshMapLayers();updateCommand();persist()};
mapZoomBox.onchange=()=>{refreshMapLayers();updateCommand();updateEstimate();persist()};
document.getElementById('imcSettings').onclick=()=>{imcPath.value=imcExePath;setImcMessage();imcDialog.showModal()};
document.getElementById('browseImc').onclick=async()=>{
 try{
  const r=await fetch('/select-imc-exe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initialPath:imcPath.value.trim()||imcExePath})});
  const j=await r.json();if(!r.ok){showImcResponseError(j,'imcPickerFailed');return}
  if(j.path){imcPath.value=j.path;setImcMessage();}
 }catch(e){setImcMessage('imcCommunicationFailed')}
};
document.getElementById('cancelImc').onclick=()=>imcDialog.close();
document.getElementById('saveImc').onclick=async()=>{
 const path=imcPath.value.trim();
 if(!path){setImcMessage('imcPathRequired');return}
 const button=document.getElementById('saveImc');button.disabled=true;setImcMessage('imcChecking');
 try{
  const r=await fetch('/imc-settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({imcExe:path})});
  const j=await r.json();if(!r.ok){showImcResponseError(j,'imcUnexpected');return}
  setImcMessage();
  imcExePath=j.imcExe;imcTemplatePath=j.templateSap||'';imcConfigured=true;imcStatus.dataset.i18n='imcValid';imcStatus.textContent=t('imcValid');imcDialog.close();await persist();updateCommand();status(t('imcSaved'));
 }catch(e){setImcMessage('imcCommunicationFailed')}
 finally{button.disabled=false}
};
// デスクトップのマウス操作は維持。電話の選択モード中だけタッチ操作を矩形指定に切り替える。
let savedTouchHandlers=null;
function updateSelectionMode(){
 const desktop=phoneEl('selectMode'),phone=phoneEl('phoneSelectMode');
 desktop.textContent=t(selectMode?'selectOn':'selectOff');desktop.classList.toggle('primary',selectMode);
 phone.textContent=t(selectMode?'phoneSelectOn':'phoneSelectOff');phone.classList.toggle('primary',selectMode);
 phone.setAttribute('aria-pressed',String(selectMode));phoneEl('phoneRangeHint').textContent=t(selectMode?'phoneSelectHint':'phonePanHint');
 map.dragging?.[selectMode?'disable':'enable']();
 const coarse=typeof window!=='undefined'&&window.matchMedia?.('(pointer:coarse)').matches;
 const touchSelecting=Boolean((phoneIsActive()||coarse)&&selectMode);
 if(touchSelecting&&!savedTouchHandlers){
  savedTouchHandlers=[map.touchZoom,map.doubleClickZoom].filter(Boolean).map(handler=>[handler,handler.enabled()]);
  for(const [handler] of savedTouchHandlers)handler.disable();
 }else if(!touchSelecting&&savedTouchHandlers){
  for(const [handler,enabled] of savedTouchHandlers)if(enabled)handler.enable();
  savedTouchHandlers=null;
 }
 phoneEl('map').classList.toggle('phone-range-select',touchSelecting);
}
function toggleSelection(){cancelTouchRange();selectMode=!selectMode;updateSelectionMode()}
phoneEl('selectMode').onclick=toggleSelection;
phoneEl('phoneSelectMode').onclick=toggleSelection;
// 範囲選択中だけ、地図ドラッグを矩形指定として扱う。
map.on('mousedown',e=>{if(!selectMode||e.originalEvent.button!==0)return;dragStart=e.latlng;dragEnd=e.latlng;if(rect)map.removeLayer(rect);rect=L.rectangle([dragStart,dragStart],{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map)});
map.on('mousemove',e=>{if(dragStart&&rect){dragEnd=e.latlng;rect.setBounds(L.latLngBounds(dragStart,dragEnd))}});
function finishRange(end){
 if(!dragStart)return;
 const start=dragStart;dragStart=null;dragEnd=null;
 const bounds=L.latLngBounds(start,end),sw=bounds.getSouthWest(),ne=bounds.getNorthEast();
 if(sw.lat===ne.lat||sw.lng===ne.lng)return;
 const selected=[sw.lat,sw.lng,ne.lat,ne.lng];
 if(selectedRegion().validate_raster&&!plausibleArea(baseMapBox.value,selected)){
  status(localized(selectedRegion().mismatch),true);return;
 }
 setBox(selected);
}
// 範囲選択はLeafletが変換した座標を使い、画面表示と入力座標のずれを防ぐ。
map.on('mouseup',e=>finishRange(e.latlng));
// 地図の外でマウスを離した場合は、地図内で最後に取得した地点を範囲の終点にする。
document.addEventListener('mouseup',()=>{if(dragStart)finishRange(dragEnd||dragStart)});
let touchRangeId=null;
function restoreRangeRectangle(){
 if(!bbox)return;
 const bounds=[[bbox[0],bbox[1]],[bbox[2],bbox[3]]];
 if(rect)rect.setBounds(bounds);else rect=L.rectangle(bounds,{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map);
}
function cancelTouchRange(){
 if(touchRangeId===null)return;
 touchRangeId=null;dragStart=null;dragEnd=null;restoreRangeRectangle();
}
const mapElement=phoneEl('map');
function touchRangePoint(e){
 const b=mapElement.getBoundingClientRect();
 return map.containerPointToLatLng([Math.max(0,Math.min(b.width,e.clientX-b.left)),Math.max(0,Math.min(b.height,e.clientY-b.top))]);
}
mapElement.addEventListener('pointerdown',e=>{
 if(!selectMode||!['touch','pen'].includes(e.pointerType)||e.target.closest('.leaflet-control'))return;
 e.preventDefault();e.stopPropagation();
 if(touchRangeId!==null){cancelTouchRange();return}
 if(!e.isPrimary)return;
 touchRangeId=e.pointerId;dragStart=touchRangePoint(e);dragEnd=dragStart;
 if(rect)map.removeLayer(rect);
 rect=L.rectangle([dragStart,dragStart],{color:'#d23636',weight:2,fillOpacity:.10}).addTo(map);
 mapElement.setPointerCapture(e.pointerId);
},{capture:true,passive:false});
mapElement.addEventListener('pointermove',e=>{
 if(e.pointerId!==touchRangeId)return;
 e.preventDefault();e.stopPropagation();dragEnd=touchRangePoint(e);
 if(rect)rect.setBounds(L.latLngBounds(dragStart,dragEnd));
},{capture:true,passive:false});
mapElement.addEventListener('pointerup',e=>{
 if(e.pointerId!==touchRangeId)return;
 e.preventDefault();e.stopPropagation();const end=touchRangePoint(e);touchRangeId=null;
 finishRange(end);restoreRangeRectangle();
},{capture:true,passive:false});
for(const name of ['pointercancel','lostpointercapture'])mapElement.addEventListener(name,e=>{if(e.pointerId===touchRangeId)cancelTouchRange()});
if(phoneMedia){
 if(phoneMedia.addEventListener)phoneMedia.addEventListener('change',()=>{cancelTouchRange();applyPhoneLayout()});
 else phoneMedia.addListener(()=>{cancelTouchRange();applyPhoneLayout()});
 applyPhoneLayout();
}

// 必須項目を確認してから、ローカルサーバー経由でPowerShellを起動する。
async function runBuild(inBackground=false){
 if(running||buildSubmitting||updateInProgress)return;
 let a=parseBox(box.value),dest=copyTo.value.trim(),name=mapName.value.trim(),imc=imcExePath,command=commandBox.value.trim();
 if(!valid(a)){status(t('bboxError'));return}
 if(localSelected()&&(!localPreview||!localIntersects(a,localPreview.bounds))){status(t('localRequired'),true,true);return}
 if(!plausibleArea(baseMapBox.value,a)){status(localized(selectedRegion().mismatch),true);return}
 if(!dest){status(t('outputMissing'));return}
 if(seaSelected()&&!seabathyConfigured){showSeabathySettings();return}
 if(namedBackend()){if(!seaNameValid(name)){status(t('seabathyNameError'));return}}
 else if(!imcConfigured){document.getElementById('imcSettings').onclick();return}
 if(name&&!/^[A-Za-z0-9-]{1,32}$/.test(name)){status(t('nameError'));return}
 if(!inBackground&&!command){status(t('commandError'));return}
 const generated=inBackground||command===generatedCommand;
 const info=selectedSource();
 if(info.rights_confirmation){
  if(info.restricted_bounds&&!withinBounds(a,info.restricted_bounds)){status(localized(info.ui_restricted),true,true);return}
  if(!confirm(localized(info.ui_confirm)))return;
  if(!inBackground){
   if(command.includes("; if ($LASTEXITCODE"))command=command.replace("; if ($LASTEXITCODE", " '--confirm-imagery-rights'; if ($LASTEXITCODE");
   else if(!command.includes('--confirm-imagery-rights')){status(language==='ja'?'編集したコマンドに --confirm-imagery-rights を指定してください。':'Add --confirm-imagery-rights to the edited build command.',true);return}
  }
 }
 buildSubmitting=true;phoneLaunchError=false;phoneEl('phoneBuild').disabled=true;
 try{
  const payload={bbox:a,copyTo:dest,at5Prefix:name,backend:inBackground?'native':backendBox.value,...(inBackground?{}:{imcExe:imc,seabathyExe:seaExe()}),confirmImageryRights:!!info.rights_confirmation,baseMap:baseMapBox.value,localFolder:localFolder.value.trim(),localCredit:localCredit.value.trim(),zoom:Number(mapZoomBox.value),lakeContours:lakeContoursBox.checked,viewAt5:document.getElementById('viewAt5').checked===true,language,coordinateFormat:coordinateFormatBox.value};
  // 編集したコマンドは実際の出力先が違う可能性があるのでCLI側で確認する。
  if(generated){
   const response=await fetch('/chart-conflicts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
   const check=await response.json();
   if(!response.ok)throw Error(check.error||t('powershellError'));
   if(!Array.isArray(check.files)||!(/^[a-f0-9]{64}$/).test(check.signature))throw Error('Invalid chart check response');
   if(check.files.length){
    const chart=name||(language==='ja'?'（地図名なし）':'(unnamed chart)');
    const fileList=check.files.slice(0,8).join('\n')+(check.files.length>8?`\n… (+${check.files.length-8})`:'');
    const actualDest=check.destination||dest;
    const message=language==='ja'?
      `既存の地図「${chart}」を上書きしますか？\n出力先: ${actualDest}\n対象: ${check.files.length} ファイル\n${fileList}\n\n新しい地図の作成・検証に成功した場合のみ置き換えます。`:
      `Replace existing chart "${chart}"?\nOutput: ${actualDest}\nFiles: ${check.files.length}\n${fileList}\n\nThe old chart will be replaced only after successful conversion and validation.`;
    if(!confirm(message)){status(language==='ja'?'地図作成をキャンセルしました。':'Chart build cancelled.');return}
    payload.overwrite=true;
   }
   payload.expectedChart=check.signature;
   if(!inBackground)command=command.replace("; if ($LASTEXITCODE", ` '--expected-chart' '${check.signature}'${payload.overwrite?" '--overwrite'":''}; if ($LASTEXITCODE`);
  }
  if(!await persist())return;
  if(!inBackground)payload.command=command;
  const r=await fetch(inBackground?'/build':'/powershell',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const j=await r.json();if(!r.ok)throw Error(j.error||t('powershellError'));
  running=true;phoneEl('runPowerShell').disabled=true;phoneEl('phoneBuild').disabled=true;
  if(inBackground){renderPhoneLog({running:true,log:'',resultKey:'buildRunning',logMode:'background'});showPhoneView('log',false);status(t('phoneBuildRunning'),true)}
  else status(t('buildRunning'),true);
  poll();
 }catch(e){
  status(connectionError(e),true,true);
  if(inBackground){phoneLaunchError=true;renderPhoneLog({running:false,log:String(e),resultKey:'buildFailed',logMode:'background'});showPhoneView('log',false);}
 }finally{buildSubmitting=false;phoneEl('phoneBuild').disabled=running;}
}
phoneEl('runPowerShell').onclick=()=>runBuild(false);
phoneEl('phoneBuild').onclick=()=>{if(phoneIsActive())runBuild(true)};
async function poll(){
 try{const r=await fetch('/log');const j=await r.json();
 if(j.running){renderPhoneLog(j);setTimeout(poll,1200)}else{
  running=false;phoneEl('runPowerShell').disabled=false;phoneEl('phoneBuild').disabled=false;
  renderPhoneLog(j);
  const key=j.logMode==='background'?({buildDone:'phoneBuildDone',buildFailed:'phoneBuildFailed',buildEnded:'phoneBuildEnded'}[j.resultKey]||'phoneBuildEnded'):(j.resultKey||'buildEnded');
  status(t(key));
 }
 }catch(e){if(phoneIsActive())phoneEl('phoneLogStatus').textContent=t('phoneConnecting');setTimeout(poll,2000)}
}
checkVersion();
(async()=>{try{const s=await (await fetch('/state')).json();language=s.language==='ja'||s.language==='en'?s.language:__DEFAULT_LANGUAGE_JSON__;languageExplicit=s.languageExplicit===true;coordinateFormatBox.value=s.coordinateFormat==='DMS'?'DMS':'DDM';copyTo.value=s.copyTo||copyTo.value;mapName.value=s.at5Prefix||'';baseMapBox.value=providerMaps[s.baseMap]?s.baseMap:'standard';localFolder.value=s.localFolder||'';localCredit.value=s.localCredit||'';mapZoomBox.value=String(s.zoom||15);lakeContoursBox.checked=Boolean(s.lakeContours)&&supportsContours(s.baseMap||'standard');document.getElementById('viewAt5').checked=s.viewAt5===true;backendBox.value=['imc','seabathy','native'].includes(s.backend)?s.backend:'native';seabathyExePath=s.seabathyExe||'';seabathyConfigured=Boolean(s.seabathyValid);refreshSeaStatus();refreshBackend();imcExePath=s.imcExe||'';imcTemplatePath=s.templateSap||'';imcConfigured=Boolean(s.imcValid);imcStatus.dataset.i18n=s.imcValid?'imcValid':'imcMissing';imcStatus.textContent=t(imcStatus.dataset.i18n);let initialBox=s.bbox||providers.regions.JP.default_bbox;const region=selectedRegion();const resetArea=!plausibleArea(baseMapBox.value,initialBox);if(resetArea)initialBox=region.default_bbox;map.setView([(initialBox[0]+initialBox[2])/2,(initialBox[1]+initialBox[3])/2],10);applyLanguage();setBox(initialBox,resetArea,true);status(resetArea?localized(region.reset):t('rangeLoaded'));if(!namedBackend()&&!s.imcValid)document.getElementById('imcSettings').onclick();if(seaSelected()&&!seabathyConfigured)showSeabathySettings();if(localSelected()&&localFolder.value.trim())await loadLocal(false)}catch(e){language=__DEFAULT_LANGUAGE_JSON__;map.setView([35.24,139.36],10);applyLanguage();setBox([35.140,139.130,35.330,139.590],false,true);imcStatus.dataset.i18n='imcUnset';imcStatus.textContent=t('imcUnset');backendBox.value='native';refreshBackend();refreshSeaStatus();updateCommand();status(connectionError(e),true,true)}})();
async function restoreBuildStatus(){
 try{
  const j=await (await fetch('/log')).json();
  renderPhoneLog(j);
  if(j.running){
   running=true;
   document.getElementById('runPowerShell').disabled=true;
   phoneEl('phoneBuild').disabled=true;
   status(t(j.logMode==='background'?'phoneBuildRunning':'buildRunning'),true);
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
    def __init__(self, test_mode=False):
        self.test_mode = test_mode
        self._test_settings = None
        self.lock = threading.Lock()
        self.settings_lock = threading.RLock()
        self.running = False
        self.updating = False
        self.log = ""
        self.log_mode = ""
        self.result = ""
        self.run_id = None
        self.local_preview = None
        self.local_preview_lock = threading.Lock()
        self.local_tile_lock = threading.Lock()
        self.local_tile_slots = threading.BoundedSemaphore(2)

    def scan_local(self, data):
        if self.test_mode:
            raise ValueError("Local imagery is not part of device test presets")
        from local_imagery import Imagery, geographic
        folder = str(data.get("folder", "")).strip()
        if not folder:
            raise ValueError("Select a local imagery folder")
        with self.local_preview_lock:
            image = Imagery(folder)
            info = image.describe()
            b = geographic(image.rasters[0].bounds)
            # 初回は先頭画像内の小範囲を選び、全域の巨大ビルドを防ぐ。
            lat, lon = (b[0]+b[2])/2, (b[1]+b[3])/2
            dy, dx = min(.01,(b[2]-b[0])/2), min(.01,(b[3]-b[1])/2)
            stream = io.BytesIO()
            overview = image.preview()
            overview.save(stream, format="PNG")
            token = uuid.uuid4().hex
            result = {**info, "initial_bbox": [lat-dy,lon-dx,lat+dy,lon+dx],
                      "url": "/local-preview/"+token+".png",
                      "tile_url": "/local-preview/"+token+"/{z}/{x}/{y}.png"}
            self.local_preview = {**result, "path": str(image.folder), "png": stream.getvalue(),
                                  "token": token, "imagery": image, "overview": overview,
                                  "tiles": OrderedDict()}
            return result

    def local_preview_tile(self, token, z, x, y):
        """現在のプレビューに限定。最大2並列・128タイルのメモリーキャッシュ。"""
        if not (0 <= z <= 19 and 0 <= x < 2**z and 0 <= y < 2**z):
            raise ValueError("Invalid local preview tile")
        preview = self.local_preview
        if not preview or token != preview["token"]:
            raise KeyError("Unknown local preview")
        key = (z, x, y)
        with self.local_tile_slots:
            if self.local_preview is not preview:
                raise KeyError("Stale local preview")
            with self.local_tile_lock:
                tiles = preview["tiles"]
                if key in tiles:
                    tiles.move_to_end(key)
                    return tiles[key]
            tile = preview["imagery"].preview_tile(preview["overview"], z, x, y)
            stream = io.BytesIO()
            tile.save(stream, format="PNG")
            body = stream.getvalue()
            with self.local_tile_lock:
                tiles[key] = body
                tiles.move_to_end(key)
                while len(tiles) > 128:
                    tiles.popitem(last=False)
            return body

    def local_args(self, data, bbox):
        from local_imagery import RIGHTS_ERROR, intersects, projected
        if self.test_mode or data.get("lakeContours"):
            raise ValueError("Local imagery is unavailable in this mode")
        if data.get("confirmImageryRights") is not True:
            raise ValueError(RIGHTS_ERROR)
        folder = str(data.get("localFolder", "")).strip()
        preview = self.local_preview
        if not folder or not preview or str(Path(folder).expanduser().resolve()) != preview["path"]:
            raise ValueError("Load the selected imagery folder first")
        if not intersects(projected(bbox), projected(preview["bounds"])):
            raise ValueError("No local imagery in selected area")
        args = ["--local-imagery", preview["path"], "--confirm-imagery-rights"]
        credit = str(data.get("localCredit", "")).strip()
        if credit:
            args.extend(["--imagery-credit", credit])
        return args

    # 前回の入力値を設定ファイルから読み込み、未設定項目は既定値で補う。
    def read_saved(self):
        if not self.test_mode:
            return self._read_normal_saved()
        # テスト起動時に通常設定を読み取り、IMC・出力先・言語などを引き継ぐ。
        # 以降はメモリー内だけに保存し、通常設定ファイルには一切書き込まない。
        with self.settings_lock:
            if self._test_settings is None:
                normal = self._read_normal_saved()
                source = normal["baseMap"]
                if source not in BASE_MAPS:
                    source = initial_region_defaults()[1]
                self._test_settings = {**normal, **test_preset(source), "baseMap": source}
            result = deepcopy(self._test_settings)
            exe = Path(result["imcExe"]) if result["imcExe"] else None
            template = Path(result["templateSap"]) if result["templateSap"] else None
            result["imcValid"] = bool(exe and exe.is_file() and template and template.is_file())
            result["seabathyValid"] = valid_seabathy_path(result["seabathyExe"])
            return result

    def _initial_region_defaults(self):
        return initial_region_defaults()

    def _read_normal_saved(self):
        default_bbox, default_base_map = self._initial_region_defaults()
        defaults = {"bbox": default_bbox, "copyTo": DEFAULT_COPY_TO, "at5Prefix": "",
                    "imcExe": DEFAULT_IMC_EXE, "templateSap": "", "backend": "native", "backendDefaultVersion": 1, "seabathyExe": "",
                    "baseMap": default_base_map, "zoom": DEFAULT_ZOOM,
                    "lakeContours": DEFAULT_LAKE_CONTOURS, "viewAt5": False, "language": DEFAULT_LANGUAGE, "languageExplicit": False,
                    "coordinateFormat": "DDM", "localFolder": "", "localCredit": ""}
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            result = {key: data.get(key, value) for key, value in defaults.items()}
            # 旧版のIMC既定値を一度だけ内製へ移行する。更新後の明示的な選択は保持する。
            if data.get("backendDefaultVersion") != 1 or result["backend"] not in ("native", "imc", "seabathy"):
                result["backend"] = "native"
            result["backendDefaultVersion"] = 1
            result["viewAt5"] = result["viewAt5"] is True
            result["languageExplicit"] = result["languageExplicit"] is True
            if result["language"] not in ("ja", "en"):
                result["language"] = DEFAULT_LANGUAGE
            if result["coordinateFormat"] not in ("DDM", "DMS"):
                result["coordinateFormat"] = "DDM"
            exe = Path(str(result["imcExe"]).strip()) if result["imcExe"] else None
            template = Path(str(result["templateSap"]).strip()) if result["templateSap"] else None
            result["imcValid"] = bool(exe and exe.is_file() and template and template.is_file())
            result["seabathyValid"] = valid_seabathy_path(result["seabathyExe"])
            return result
        except (OSError, ValueError, TypeError):
            return {**defaults, "imcValid": False, "seabathyValid": False}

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
        backend = str(data.get("backend", previous.get("backend", "native")))
        seabathy_exe = str(data.get("seabathyExe", previous.get("seabathyExe", ""))).strip().strip('"')
        if backend not in ("imc", "seabathy", "native"):
            raise ValueError("Invalid conversion backend")
        base_map = str(data.get("baseMap", previous.get("baseMap", DEFAULT_BASE_MAP)))
        zoom = int(data.get("zoom", previous.get("zoom", DEFAULT_ZOOM)))
        lake_contours = bool(data.get("lakeContours", previous.get("lakeContours", DEFAULT_LAKE_CONTOURS)))
        language = str(data.get("language", previous.get("language", DEFAULT_LANGUAGE)))
        coordinate_format = str(data.get("coordinateFormat", previous.get("coordinateFormat", "DDM")))
        if coordinate_format not in ("DDM", "DMS"):
            raise ValueError("Coordinate format must be DDM or DMS")
        if language not in ("ja", "en"):
            raise ValueError("Language must be ja or en")
        if base_map not in BASE_MAPS and not (base_map == "local_imagery" and not self.test_mode):
            raise ValueError("背景地図の指定が不正です")
        if zoom not in (15, 16, 17):
            raise ValueError("ズームレベルは15～17から選択してください")
        if base_map != "local_imagery":
            validate_ui_zoom(base_map, zoom)
        elif lake_contours:
            raise ValueError("Local imagery does not support lake contours")
        saved = {"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                 "imcExe": imc_exe, "templateSap": template_sap, "backend": backend, "backendDefaultVersion": 1, "seabathyExe": seabathy_exe,
                 "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours,
                 "viewAt5": data.get("viewAt5", previous.get("viewAt5", False)) is True,
                 "language": language, "languageExplicit": data.get("languageExplicit", previous.get("languageExplicit", False)) is True,
                 "coordinateFormat": coordinate_format,
                 "localFolder": str(data.get("localFolder", previous.get("localFolder", ""))).strip(),
                 "localCredit": str(data.get("localCredit", previous.get("localCredit", ""))).strip()}
        if self.test_mode:
            self._test_settings = deepcopy(saved)
            return saved
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        # 設定ファイルを一括置換し、同時読み込みで不完全なJSONが見えないようにする。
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
            raise ImcConfigurationError(f"InsightMapCreator.exeがありません: {imc_exe}",
                                        "imcExecutableMissing", [imc_exe])
        template_sap = find_raster_template(imc_exe)
        saved = self.read_saved()
        saved["imcExe"] = str(imc_exe)
        saved["templateSap"] = str(template_sap)
        result = self.save(saved)
        result["imcConfigured"] = True
        return result

    def set_seabathy(self, data):
        raw = str(data.get("seabathyExe", "")).strip().strip('"')
        if not valid_seabathy_path(raw):
            raise ValueError("sat2at5.exe not found / sat2at5.exeが見つかりません")
        with self.settings_lock:
            saved = self.read_saved()
            saved["seabathyExe"] = str(Path(raw).expanduser().resolve())
            return self.save(saved)

    def resolve_converter(self, data, saved, name):
        backend = data.get("backend", saved.get("backend", "native"))
        if backend == "native":
            from at5_output import validate_chart_name
            validate_chart_name(name)
            return {"backend": backend}, ["--backend", backend]
        if backend == "seabathy":
            from seabathy_backend import validate_project_name
            validate_project_name(name)
            raw = str(data.get("seabathyExe", saved.get("seabathyExe", ""))).strip().strip('"')
            exe = Path(raw).expanduser().resolve()
            if not valid_seabathy_path(raw):
                raise FileNotFoundError("sat2at5.exe not found")
            return {"backend": backend, "seabathyExe": str(exe)}, ["--backend", backend, "--seabathy-exe", str(exe)]
        if backend != "imc":
            raise ValueError("Invalid conversion backend")
        exe = Path(str(data.get("imcExe") or saved.get("imcExe", "")).strip()).expanduser()
        template = Path(str(saved.get("templateSap", "")).strip()) if saved.get("templateSap") else None
        if not exe.is_file():
            raise FileNotFoundError(f"InsightMapCreator.exeがありません: {exe}")
        if template is None or not template.is_file():
            template = find_raster_template(exe)
        args = ["--backend", "imc", "--imc-exe", str(exe), "--template-sap", str(template)]
        settings = {"backend": backend, "imcExe": str(exe), "templateSap": str(template)}
        return settings, args

    # 電話レイアウト専用ビルド。PCの変換エンジン設定とは独立させる。
    def start_build(self, data):
        if data.get("backend", "native") != "native":
            raise ValueError("Phone builds support only the native Python backend")
        with self.lock:
            if self.running or self.updating:
                raise RuntimeError("Buildまたは更新はすでに実行中です")
            bbox = validate_bbox(data.get("bbox"))
            copy_to = str(data.get("copyTo", "")).strip()
            at5_prefix = validate_at5_prefix(data.get("at5Prefix", ""))
            base_map = str(data.get("baseMap", DEFAULT_BASE_MAP))
            zoom = int(data.get("zoom", DEFAULT_ZOOM))
            lake_contours = bool(data.get("lakeContours", DEFAULT_LAKE_CONTOURS))
            if (base_map not in BASE_MAPS and base_map != "local_imagery") or zoom not in (15, 16, 17):
                raise ValueError("背景地図またはズームレベルの指定が不正です")
            local_args = self.local_args(data, bbox) if base_map == "local_imagery" else []
            output_source = "local-"+self.local_preview["signature"][:12] if local_args else base_map
            if not local_args:
                validate_ui_zoom(base_map, zoom)
                validate_area(base_map, bbox)
                info = TILE_SOURCES[base_map]
                if info.get("rights_confirmation") and data.get("confirmImageryRights") is not True:
                    raise ValueError(info["rights_error"])
                if info.get("restricted_bounds"):
                    from map_providers import validate_raster
                    validate_raster(base_map, bbox, zoom)
            saved = self.read_saved()
            if not copy_to:
                raise ValueError("出力先パスを指定してください")
            if not Path(copy_to).is_dir():
                raise ValueError(f"出力先フォルダーがありません: {copy_to}")
            _, converter_args = self.resolve_converter({**data, "backend": "native"}, saved, at5_prefix)
            check = output_chart_check(data)
            expected_chart = data.get("expectedChart")
            overwrite = data.get("overwrite") is True
            if expected_chart is not None and expected_chart != check["signature"]:
                raise RuntimeError("Output chart changed. Please confirm and build again.")
            if check["files"] and not (overwrite and expected_chart == check["signature"]):
                raise RuntimeError("AT5 chart name already exists. Confirm replacement first.")
            if overwrite and expected_chart != check["signature"]:
                raise RuntimeError("Chart replacement requires confirmation.")
            if not BUILDER.is_file():
                raise FileNotFoundError(f"Buildスクリプトがありません: {BUILDER}")
            self.save({"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                       "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours,
                       "viewAt5": data.get("viewAt5", saved.get("viewAt5", False)),
                       "localFolder": data.get("localFolder", ""), "localCredit": data.get("localCredit", ""),
                       "language": data.get("language", saved.get("language", DEFAULT_LANGUAGE)),
                       "coordinateFormat": data.get("coordinateFormat", saved.get("coordinateFormat", "DDM"))})
            self.running = True
            self.log = ""
            self.log_mode = "background"
            self.run_id = None
            self.result = "buildRunning"

        # 変換スクリプトを実行し、進行ログと終了結果を状態へ反映する。
        def worker():
            command = [
                sys.executable, "-u", str(BUILDER),
                "--bbox", *[str(v) for v in bbox],
                "--zoom", str(zoom), *(local_args or ["--base-map", base_map]),
                *(["--lake-contours"] if lake_contours else []),
                *converter_args,
                "--output-dir", output_dir_for_bbox(bbox, output_source, zoom, lake_contours, test_mode=self.test_mode),
                "--min-resolution", "1",
                "--max-resolution", "8192",
                "--filter-alpha", "0",
                "--copy-to", copy_to,
            ]
            if not local_args and TILE_SOURCES[base_map].get("rights_confirmation"):
                command.append("--confirm-imagery-rights")
            if data.get("viewAt5") is True:
                command.append("--view-at5")
            if at5_prefix:
                command.extend(["--at5-prefix", at5_prefix])
            command.extend(["--expected-chart", check["signature"]])
            if overwrite:
                command.append("--overwrite")
            try:
                code = self.execute_background(command)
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

    # パッケージ版は実行方法だけを差し替えられる。PCでは従来の子プロセスを使用。
    def execute_background(self, command):
        proc = subprocess.Popen(
            command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        chunks = deque(maxlen=500)
        assert proc.stdout is not None
        with proc.stdout:
            for line in proc.stdout:
                chunks.append(line[-16384:])
                with self.lock:
                    self.log = "".join(chunks)[-200000:]
        return proc.wait()

    # 編集済みのPowerShellコマンドを別ウィンドウで実行する。
    def launch_powershell(self, data, completion_url):
        if os.name != "nt":
            raise RuntimeError("PowerShell実行ボタンはWindows上で起動した場合に使えます")
        with self.lock:
            if self.running or self.updating:
                raise RuntimeError("Buildまたは更新はすでに実行中です")
        bbox = validate_bbox(data.get("bbox"))
        copy_to = str(data.get("copyTo", "")).strip()
        at5_prefix = validate_at5_prefix(data.get("at5Prefix", ""))
        saved = self.read_saved()
        if not copy_to:
            raise ValueError("出力先パスを指定してください")
        if not Path(copy_to).is_dir():
            raise ValueError(f"出力先フォルダーがありません: {copy_to}")
        converter_settings, converter_args = self.resolve_converter(data, saved, at5_prefix)
        if not BUILDER.is_file():
            raise FileNotFoundError(f"Buildスクリプトがありません: {BUILDER}")
        base_map = str(data.get("baseMap", DEFAULT_BASE_MAP))
        zoom = int(data.get("zoom", DEFAULT_ZOOM))
        lake_contours = bool(data.get("lakeContours", DEFAULT_LAKE_CONTOURS))
        if base_map == "local_imagery":
            self.local_args(data, bbox)
        elif base_map not in BASE_MAPS:
            raise ValueError("背景地図の指定が不正です")
        else:
            validate_area(base_map, bbox)
        self.save({"bbox": bbox, "copyTo": copy_to, "at5Prefix": at5_prefix,
                   **converter_settings,
                   "baseMap": base_map, "zoom": zoom, "lakeContours": lake_contours,
                   "viewAt5": data.get("viewAt5", saved.get("viewAt5", False)),
                   "localFolder": data.get("localFolder", saved.get("localFolder", "")),
                   "localCredit": data.get("localCredit", saved.get("localCredit", "")),
                   "language": data.get("language", saved.get("language", DEFAULT_LANGUAGE)),
                    "coordinateFormat": data.get("coordinateFormat", saved.get("coordinateFormat", "DDM"))})
        ps_command = str(data.get("command", "")).strip()
        if not ps_command:
            raise ValueError("PowerShellコマンドが空です")
        if base_map == "local_imagery" and ("--local-imagery" not in ps_command or "--confirm-imagery-rights" not in ps_command):
            raise ValueError("Local imagery command must specify --local-imagery and --confirm-imagery-rights")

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
            if self.running or self.updating:
                raise RuntimeError("Buildまたは更新はすでに実行中です")
            self.running = True
            self.run_id = run_id
            self.log = ""
            self.log_mode = "terminal"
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
                        lake_contours=DEFAULT_LAKE_CONTOURS, *, test_mode=False):
    tag = "-".join(("m" if value < 0 else "p") + f"{round(abs(value) * 1_000_000):09d}" for value in bbox)
    source = base_map + ("-lake" if lake_contours else "") + f"-z{zoom}"
    prefix = "map-test-ui" if test_mode else "map-ui"
    name = f"{prefix}-{source}-{tag}"
    work = os.environ.get("AT5_APP_WORK_DIR")
    return str(Path(work) / name) if work else name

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
    return plausible_area("usgs_topo", bbox)

def plausible_ca_area(bbox):
    return plausible_area("cbmt", bbox)

def plausible_gsi_area(bbox):
    return plausible_area("standard", bbox)

# Windowsのフォルダー選択画面でAT5の保存先を選ぶ。
def select_output_directory(data, title="出力先フォルダーを選択"):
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
            title=title,
            initialdir=str(initial_path),
            mustexist=True,
        )
    finally:
        root.destroy()
    return {"path": selected} if selected else {"cancelled": True}


def valid_seabathy_path(raw):
    if not raw:
        return False
    path = Path(str(raw).strip().strip('"')).expanduser()
    return path.name.lower() == "sat2at5.exe" and path.is_file()


# 同一地図の複数解像度を明示的に選択できるWindowsファイルダイアログ。
def select_at5_files(data):
    if os.name != "nt":
        raise RuntimeError("ファイル選択画面はWindows上で利用できます")
    import tkinter as tk
    from tkinter import filedialog
    initial = Path(str(data.get("initialPath") or Path.home())).expanduser()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.askopenfilenames(
            parent=root, initialdir=str(initial if initial.is_dir() else Path.home()),
            title="AT5 Map Viewer - 同じ地図のAT5を選択 / Select AT5 files of one chart",
            filetypes=(("AT5", "*.at5"),),
        )
    finally:
        root.destroy()


def chart_selection(paths):
    if len(paths) != 1:
        return paths
    selected = paths[0]
    # 先頭文字が明示されている地図の同一シリーズだけを集める。
    # 無名や未知の形式、別の地図名は自動で混ぜない。
    match = re.fullmatch(r"([A-Za-z0-9-]+)_3DTexture_\d+(?:_\d+)?\.at5", selected.name, re.IGNORECASE)
    if not match:
        return paths
    pattern = re.compile(re.escape(match[1]) + r"_3DTexture_\d+(?:_\d+)?\.at5", re.IGNORECASE)
    return sorted(p for p in selected.parent.iterdir() if p.is_file() and pattern.fullmatch(p.name))


# 既存AT5は元画像や変換器を使わず、内製デコーダーで実ファイルを表示する。
def open_existing_at5(data):
    from at5_decoder import files_for, open_chart
    from at5_map_viewer import export_viewer
    selected = select_at5_files(data)
    if not selected:
        return {"cancelled": True}
    paths = [files_for(Path(path))[0] for path in selected if Path(path).is_file()]
    if len(paths) != len(selected):
        raise ValueError("AT5 file not found")
    levels = open_chart(chart_selection(paths), "native")
    folder = Path(tempfile.mkdtemp(prefix="at5-viewer-"))
    try:
        target = export_viewer(levels, folder / "viewer")
        if not webbrowser.open(target.as_uri()):
            raise RuntimeError("Could not launch browser")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {"opened": True}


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
            title="sat2at5.exeを選択" if data.get("backend") == "seabathy" else "InsightMapCreator.exeを選択",
            initialdir=str(initial_dir),
            filetypes=((("sat2at5.exe", "sat2at5.exe") if data.get("backend") == "seabathy" else ("InsightMapCreator.exe", "InsightMapCreator.exe")),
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

def output_chart_check(data):
    from at5_output import chart_snapshot, chart_signature, source_notice_filename
    raw = str(data.get("copyTo", "")).strip()
    if not raw or not Path(raw).is_dir():
        raise ValueError(f"出力先フォルダーがありません: {raw}")
    destination = Path(raw).resolve()
    name = validate_at5_prefix(data.get("at5Prefix", ""))
    base_map = str(data.get("baseMap", DEFAULT_BASE_MAP))
    if base_map not in BASE_MAPS and base_map != "local_imagery":
        raise ValueError("Invalid base map")
    zoom = int(data.get("zoom", DEFAULT_ZOOM))
    if zoom not in (15, 16, 17):
        raise ValueError("Invalid zoom")
    notice = source_notice_filename(name, {"base_map": base_map, "zoom": zoom,
                                          "requested_bbox": validate_bbox(data.get("bbox"))})
    existing = chart_snapshot(destination, name, notice)
    return {"files": sorted(existing), "destination": str(destination),
            "signature": chart_signature(destination, name, notice, existing)}


def preview_source_for_path(path):
    route = path.split("/")[1] if path.startswith("/") else ""
    return next((key for key, info in TILE_SOURCES.items()
                 if info.get("preview_route") == route), None)


def render_html(test_mode=False):
    config = ui_configuration(test_mode=test_mode)
    if not test_mode:
        from copy import deepcopy
        config = deepcopy(config)
        config["regions"]["LOCAL"] = {
            "ui_label": {"ja":"ローカル画像（全地域）","en":"Local imagery (any region)"},
            "bounds": [-85,-180,85,180], "default_bbox": [35.14,139.13,35.33,139.59],
            "validate_raster": True,
            "mismatch": {"ja":"有効な座標を選択してください。","en":"Select valid coordinates."}}
        config["maps"]["local_imagery"] = {
            "region":"LOCAL", "ui_label":{"ja":"ローカル航空写真 / GeoTIFF","en":"Local aerial imagery / GeoTIFF"},
            "preview":[], "max_zoom":17, "rights_confirmation":True,
            "ui_confirm":{"ja":"選択した画像の変換・利用許諾を確認しましたか？ 欠落・透明部分は黒背景になります。",
                          "en":"Have you confirmed the rights to convert and use these images? Missing or transparent areas will be black."},
            "availability":{"ja":"ローカル画像のみ。GeoTIFF対応。透明部分は黒背景。MrSIDは未対応。",
                            "en":"Local GeoTIFF only. Transparent areas become black. MrSID is unsupported."}}
    options = "\n".join(f'<option value="{html_escape(key)}">{html_escape(info["ui_label"]["ja"])}</option>'
                        for key, info in config["maps"].items())
    # 背景地図が存在する国だけを、既存の背景地図と同じ順番で表示する。
    countries = dict.fromkeys(info["region"] for info in config["maps"].values())
    country_options = "\n".join(
        f'<option value="{html_escape(code)}">{html_escape(config["regions"][code]["ui_label"]["ja"])}</option>'
        for code in countries)
    # scriptタグ内のJSONに終了タグがそのまま現れないようにする。
    config_json = json.dumps(config, ensure_ascii=True).replace("<", "\\u003c")
    return (HTML.replace("__PYTHON_EXECUTABLE_JSON__", json.dumps(sys.executable))
            .replace("__TOOL_ROOT_JSON__", json.dumps(str(ROOT)))
            .replace("__TOOL_VERSION__", TOOL_VERSION)
            .replace("__DEFAULT_LANGUAGE_JSON__", json.dumps(DEFAULT_LANGUAGE))
            .replace("__MAP_OPTIONS__", options)
            .replace("__COUNTRY_OPTIONS__", country_options)
            .replace("__TEST_MODE_JSON__", json.dumps(test_mode))
            .replace("__TEST_MODE_BANNER__", '<p id="testModeBanner" class="note warning" data-i18n="testModeNotice">実機テストモード / Device test mode</p>' if test_mode else "")
            .replace("__PROVIDER_CONFIG_JSON__", config_json))


# ローカルブラウザー画面からのHTTP要求を処理する。
class Handler(BaseHTTPRequestHandler):
    # 画面、保存設定、実行状況のGET要求を返す。
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            body = render_html(state.test_mode).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/favicon.ico" and (ROOT / "at5-app-icon.ico").is_file():
            body = (ROOT / "at5-app-icon.ico").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/x-icon")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/version-check":
            checker = getattr(self.server, "version_check", None)
            self.send_json(200, {"newer": checker.wait() if checker else None})
        elif path.startswith("/local-preview/"):
            preview = state.local_preview
            tile = re.fullmatch(r"/local-preview/([0-9a-f]{32})/([0-9]{1,2})/([0-9]{1,6})/([0-9]{1,6})\.png", path)
            if tile:
                try:
                    body = state.local_preview_tile(tile[1], *map(int, tile.groups()[1:]))
                except (KeyError, ValueError):
                    self.send_error(404)
                    return
                except Exception:
                    traceback.print_exc()
                    self.send_error(500, "Local imagery preview failed")
                    return
            elif preview and path == preview["url"]:
                body = preview["png"]
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif preview_source_for_path(path):
            try:
                from map_raster_source import fetch_tile, inverse_world_pixel, TILE_SIZE
                source = preview_source_for_path(path)
                _, _, zs, xs, ys = path.split("/")
                z, x, y = int(zs), int(xs), int(ys.removesuffix(".png"))
                if not (11 <= z <= 17 and 0 <= x < 2**z and 0 <= y < 2**z):
                    raise ValueError("Invalid contour tile coordinates")
                west, north = inverse_world_pixel(x*TILE_SIZE, y*TILE_SIZE, z)
                east, south = inverse_world_pixel((x+1)*TILE_SIZE, (y+1)*TILE_SIZE, z)
                if not intersects_tile(source, west, south, east, north):
                    self.send_error(404)
                    return
                tile = fetch_tile(z, x, y, STATE_DIR / "preview-cache",
                                  source=source, optional=True)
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
                self.send_error(502, "Contour tile unavailable")
        elif path == "/state":
            self.send_json(200, state.read_saved())
        elif path == "/log":
            with state.lock:
                self.send_json(200, {"running": state.running, "log": state.log,
                                     "resultKey": state.result, "logMode": state.log_mode})
        else:
            self.send_error(404)

    # 設定保存、パス選択、変換起動のPOST要求を振り分ける。
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if path == "/package-update":
                # 任意のサイトからローカルPCのインストーラーを起動できないようにする。
                expected = f"127.0.0.1:{self.server.server_port}"
                if (os.name != "nt" or self.headers.get("Host") != expected
                        or self.headers.get("Origin") != "http://" + expected
                        or not isinstance(getattr(self.server, "version_check", None), ReleaseCheck)
                        or state.test_mode):
                    self.send_error(403)
                    return
                with state.lock:
                    if state.running or state.updating:
                        raise RuntimeError("Build or update in progress")
                    state.updating = True
                package = None
                try:
                    asset = self.server.version_check.confirm(data.get("version"))
                    package = download_package(asset, STATE_DIR / "updates")
                    subprocess.Popen([str(package)], cwd=package.parent,
                                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
                except BaseException:
                    if package is not None:
                        shutil.rmtree(package.parent, ignore_errors=True)
                    with state.lock:
                        state.updating = False
                    raise
                # Inno Setupが使用中のファイルを置換できるよう、起動元だけ終了する。
                self.send_json(200, {"started": True})
                self.server.shutdown()
            elif path == "/select-output-dir":
                self.send_json(200, select_output_directory(data))
            elif path == "/select-imagery-dir":
                self.send_json(200, select_output_directory(data, "航空写真フォルダーを選択"))
            elif path == "/local-imagery-preview":
                self.send_json(200, state.scan_local(data))
            elif path == "/select-imc-exe":
                self.send_json(200, select_imc_executable(data))
            elif path == "/imc-settings":
                self.send_json(200, state.set_imc(data))
            elif path == "/seabathy-settings":
                self.send_json(200, state.set_seabathy(data))
            elif path == "/open-at5-viewer":
                self.send_json(200, open_existing_at5(data))
            elif path == "/state":
                self.send_json(200, state.save(data))
            elif path == "/chart-conflicts":
                self.send_json(200, output_chart_check(data))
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
            payload = {"error": str(exc)}
            if isinstance(exc, ImcConfigurationError):
                payload.update(errorKey=exc.error_key, paths=exc.paths)
            self.send_json(400, payload)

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
def main(argv=None):
    global state
    parser = argparse.ArgumentParser(description="AT5 Map Builder")
    parser.add_argument("--test", action="store_true", help="Device test mode (normal settings are not changed)")
    args = parser.parse_args(argv)
    state = AppState(test_mode=args.test)
    if sys.version_info < (3, 9):
        raise SystemExit("Python 3.9 or later is required.")
    if not BUILDER.is_file():
        raise SystemExit(f"Buildスクリプトがありません: {BUILDER}")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    if os.name == "nt" and not args.test:
        server.version_check = ReleaseCheck(TOOL_VERSION, "windows")
        server.version_check.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"AT5範囲設定UI: {url}", flush=True)
    print("ブラウザーの利用中は、この起動元ターミナルを閉じないでください。 / Keep this launcher terminal open while using the browser.", flush=True)
    if args.test:
        print("実機テストモード / Device test mode: settings are kept in memory.", flush=True)
    else:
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
