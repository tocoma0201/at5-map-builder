"""Android組込み専用ランタイム。WindowsのHTTPサーバー・変換起動は変更しない。"""
from collections import deque
from contextlib import redirect_stdout, redirect_stderr
import importlib
import io
import json
import math
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import threading
import traceback
from html import escape
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs
import zipfile

# Chaquopyの展開済みアプリパッケージを通常のPythonモジュールとして読む。
sys.path.insert(0, str(Path(__file__).resolve().parent))
# データはAndroid用ステージングで配置する。PC版の環境変数は変更しない。
geo_data = Path(__file__).resolve().parent / "geo_data"
if (geo_data / "proj/proj.db").is_file():
    os.environ["PROJ_DATA"] = str(geo_data / "proj")
    os.environ["PROJ_LIB"] = str(geo_data / "proj")
    os.environ["PROJ_NETWORK"] = "OFF"
    os.environ["GDAL_DATA"] = str(geo_data / "gdal")
import at5_map_builder_ui as ui
import build_at5_map as builder
import at5_native
from mobile_bc1 import encode_bc1
from at5_output import chart_snapshot, validate_chart_name
from at5_decoder import files_for, open_chart
from at5_map_viewer import export_viewer
from version_check import ReleaseCheck, download_package

server = None
app = None
base = None
token = secrets.token_urlsafe(32)
# PCには影響しない。Android内だけPillowの代わりにBC1を圧縮。
# アプリ起動時に確実に検証し、変換不能な場合は画面で知らせる。


class Log(io.TextIOBase):
    def __init__(self, state):
        self.state = state
        self.lines = deque(maxlen=500)
        self.partial = ""
        self.lock = threading.Lock()

    def write(self, text):
        with self.lock:
            lines = (self.partial + text).split("\n")
            self.partial = lines.pop()[-16384:]
            self.lines.extend(line[-16384:]+"\n" for line in lines)
            with self.state.lock:
                self.state.log = ("".join(self.lines)+self.partial)[-200000:]
        return len(text)

    def flush(self):
        pass


class MobileState(ui.AppState):
    def __init__(self, folder, device_language="", device_country=""):
        super().__init__()
        self.set_device_locale(device_language, device_country)
        self.folder = Path(folder).resolve()
        self.charts = self.folder / "charts"
        self.work = self.folder / "work"
        self.viewers = self.folder / "viewers"
        for d in (self.charts, self.work, self.viewers):
            d.mkdir(parents=True, exist_ok=True)
        self.viewer_url = ""
        self.viewer_pending = False
        self.io_lock = threading.RLock()
        self.imagery_root = self.folder / "imagery"
        self.imagery_root.mkdir(exist_ok=True)
        self.imagery_marker = self.imagery_root / "current.json"
        self.imagery_pending = None
        self.geo_enabled = False
        self.geo_error = ""
        self.current_imagery = None
        try:
            from local_imagery import dependencies
            rio, _ = dependencies()
            # ネイティブライブラリとPROJデータの両方を確認する。失敗時はオンライン版を維持。
            rio.crs.CRS.from_epsg(26915)
            self.geo_enabled = True
        except Exception as exc:
            self.geo_error = str(exc)
        try:
            candidate = self.imagery_root / json.loads(self.imagery_marker.read_text())["folder"]
            if self.is_imagery_dir(candidate):
                self.current_imagery = candidate
        except (OSError, ValueError, KeyError, TypeError):
            pass
        # 強制終了した取り込みの残骸だけを掃除。元の端末ファイルには触れない。
        for candidate in self.imagery_root.glob("import-*"):
            if self.is_imagery_dir(candidate) and candidate != self.current_imagery:
                try:
                    shutil.rmtree(candidate)
                except OSError:
                    pass  # 次回起動時に再試行。オンライン地図を妨げない。

    def is_imagery_dir(self, path):
        return (path.is_dir() and not path.is_symlink() and
                path.resolve().parent == self.imagery_root.resolve() and
                re.fullmatch(r"import-[0-9a-f]{32}", path.name) is not None)

    def require_imagery(self, folder):
        if not self.geo_enabled:
            raise ValueError("Android GeoTIFF unavailable: "+self.geo_error)
        if (self.current_imagery is None or not self.is_imagery_dir(self.current_imagery)
                or str(folder) != str(self.current_imagery)):
            raise ValueError("Select an imagery folder in the Android file picker.")
        return self.current_imagery

    def scan_local(self, data):
        with self.io_lock:
            self.require_imagery(data.get("folder", ""))
            if self.running or self.imagery_pending:
                raise RuntimeError("Build or imagery import in progress")
            # 取り込み時に検査済みで、参照先はアプリ内の不変コピー。
            preview = self.local_preview
            if preview and preview["path"] == str(self.current_imagery):
                return {k: preview[k] for k in ("bounds","files","crs","resolutions","signature",
                                                 "initial_bbox","url","tile_url")}
            return super().scan_local(data)

    def begin_imagery_import(self):
        with self.io_lock:
            if not self.geo_enabled:
                raise ValueError("Android GeoTIFF unavailable: "+self.geo_error)
            if self.running or self.imagery_pending:
                raise RuntimeError("Build or imagery import in progress")
            folder = self.imagery_root / ("import-"+secrets.token_hex(16))
            folder.mkdir()
            self.imagery_pending = folder
            return str(folder)

    def remove_imagery_snapshot(self, folder):
        if folder is None or not self.is_imagery_dir(folder):
            return
        # プレビュータイルの処理中に元コピーを削除しない。
        with self.local_tile_slots:
            with self.local_tile_slots:
                try:
                    shutil.rmtree(folder)
                except OSError:
                    pass  # マーカー更新後の掃除は次回起動でも再試行できる。

    def cancel_imagery_import(self):
        with self.io_lock:
            folder, self.imagery_pending = self.imagery_pending, None
            self.remove_imagery_snapshot(folder)

    def finish_imagery_import(self):
        with self.io_lock:
            folder = self.imagery_pending
            if self.running or folder is None or not self.is_imagery_dir(folder):
                raise RuntimeError("No imagery import in progress")
            old, old_preview = self.current_imagery, self.local_preview
            try:
                super().scan_local({"folder": str(folder)})
                tmp = self.imagery_marker.with_suffix(".tmp")
                tmp.write_text(json.dumps({"folder":folder.name}), encoding="utf-8")
                os.replace(tmp, self.imagery_marker)
            except Exception:
                self.local_preview = old_preview
                raise
            self.current_imagery, self.imagery_pending = folder, None
            self.remove_imagery_snapshot(old)
            return str(folder)

    def clear_imagery(self):
        with self.io_lock:
            if self.running or self.imagery_pending:
                raise RuntimeError("Build or imagery import in progress")
            self.imagery_marker.unlink(missing_ok=True)
            old, self.current_imagery = self.current_imagery, None
            self.local_preview = None
            self.remove_imagery_snapshot(old)


    def set_device_locale(self, device_language, device_country):
        # PythonのlocaleはAndroid本体の設定を反映しない場合がある。
        with self.settings_lock:
            self.device_language = ("ja" if device_language.lower() == "ja" else "en") if device_language else ui.windows_default_language()
            self.device_country = device_country.upper() or ("JP" if self.device_language == "ja" else "US")
            ui.DEFAULT_LANGUAGE = self.device_language

    def _initial_region_defaults(self):
        region = ui.REGIONS.get(self.device_country, ui.REGIONS["US"])
        return region["default_bbox"], region["default_source"]

    def read_saved(self):
        data = super().read_saved()
        # 旧版が自動保存した英語と手動選択を区別できないため、初回だけ端末言語に戻す。
        # 新版で明示的に言語を選択した場合は、地図設定と同様に保存する。
        if not data["languageExplicit"]:
            data["language"] = self.device_language
        data.update(copyTo=str(self.charts),backend="native",imcValid=False,seabathyValid=False)
        data["localFolder"] = str(self.current_imagery) if self.geo_enabled and self.current_imagery else ""
        if data.get("baseMap") == "local_imagery" and not self.geo_enabled:
            data["baseMap"] = "standard"
        return data

    def save(self, data):
        if data.get("baseMap") == "local_imagery" and not self.geo_enabled:
            raise ValueError("Android GeoTIFF unavailable")
        return super().save({**data,"copyTo":str(self.charts),"backend":"native",
                             "localFolder":str(self.current_imagery) if self.current_imagery else "",
                             "imcExe":"","seabathyExe":"","templateSap":""})

    def build_data(self, data):
        if data.get("backend","native") != "native":
            raise ValueError("Android supports the native engine only.")
        if self.imagery_pending:
            raise RuntimeError("Imagery import in progress")
        if data.get("baseMap") == "local_imagery":
            self.require_imagery(data.get("localFolder", ""))
        if data.get("copyTo") != str(self.charts):
            raise ValueError("Android output must be the app chart folder.")
        return data

    def start_build(self, data):
        with self.io_lock:
            self.build_data(data)
            bbox = ui.validate_bbox(data.get("bbox"))
            zoom = int(data.get("zoom",15))
            if zoom not in (15,16,17):
                raise ValueError("Invalid zoom")
            from map_raster_source import world_pixel
            x,y = world_pixel(bbox[1],bbox[2],zoom)
            xx,yy = world_pixel(bbox[3],bbox[0],zoom)
            if (xx-x)*(yy-y)>16_000_000 or max(xx-x,yy-y)>8192:
                raise ValueError("Android: select a smaller area or lower zoom (max 16 million source pixels / 8192 px per side).")
            if not self.running:
                self.viewer_pending = False
                self.viewer_url = ""
            return super().start_build(data)

    def make_viewer(self, paths):
        levels = open_chart(paths, "native")
        key = secrets.token_hex(16)
        folder = self.viewers / key
        export_viewer(levels, folder)
        return "/viewer/"+key+"/index.html"

    def run_script(self, command, **kw):
        name = Path(command[1]).name
        args = command[2:]
        if name == "build_map_raster.py":
            import build_map_raster
            code = build_map_raster.main(args)
        elif name == "at5_validator.py":
            import at5_validator
            code = at5_validator.main(args)
        elif name == "at5_map_viewer.py":
            source = Path(args[args.index("--input")+1])
            self.viewer_url = self.make_viewer(files_for(source))
            self.viewer_pending = True
            code = 0
        else:
            raise RuntimeError("Android: unsupported script "+name)
        return SimpleNamespace(returncode=code or 0)

    def execute_background(self, command):
        log = Log(self)
        ctx = builder.script_runner.set(self.run_script)
        try:
            with redirect_stdout(log), redirect_stderr(log):
                try:
                    builder.main(command[3:])
                    return 0
                except SystemExit as exc:
                    return int(exc.code or 0)
                except Exception:
                    traceback.print_exc()
                    return 1
        finally:
            builder.script_runner.reset(ctx)

    def chart_names(self):
        return sorted({m[1] for p in self.charts.iterdir()
                       if (m:=re.fullmatch(r"([A-Za-z0-9-]+)_3DTexture_\d+(?:_\d+)?\.at5",p.name,re.I))})



# GPSはAndroid専用。PCやブラウザーからはボタンも権限要求も行わない。
ANDROID_GPS_DIALOG = """
<dialog id="androidGpsDialog" aria-labelledby="androidGpsTitle">
<h2 id="androidGpsTitle" data-i18n="gpsTitle">現在地から範囲指定</h2>
<p class="note" data-i18n="gpsHelp">GPSの位置を中心に、地図の横幅と縦幅を指定します。</p>
<div class="gps-dimensions">
<div><label id="androidGpsWidthLabel" for="androidGpsWidthPreset" data-i18n="gpsWidth">横幅（東西）</label>
<select id="androidGpsWidthPreset">__GPS_DISTANCE_OPTIONS__</select>
<input id="androidGpsWidth" aria-labelledby="androidGpsWidthLabel androidGpsCustomUnit" type="number" inputmode="numeric" min="10" max="50000" step="1" value="2000" hidden></div>
<div><label id="androidGpsHeightLabel" for="androidGpsHeightPreset" data-i18n="gpsHeight">縦幅（南北）</label>
<select id="androidGpsHeightPreset">__GPS_DISTANCE_OPTIONS__</select>
<input id="androidGpsHeight" aria-labelledby="androidGpsHeightLabel androidGpsCustomUnit" type="number" inputmode="numeric" min="10" max="50000" step="1" value="2000" hidden></div>
</div>
<p id="androidGpsCustomUnit" class="note" data-i18n="gpsSizeNote">カスタムは各10〜50,000m。広い範囲はズームレベルを下げてください。</p>
<p id="androidGpsStatus" class="note" role="status"></p>
<div class="actions">
<button type="button" id="androidGpsCancel" data-i18n="cancel">キャンセル</button>
<button type="button" id="androidGpsApply" class="primary" data-i18n="gpsApply">現在地を取得して設定</button>
</div></dialog>
"""

# 両軸で同じ距離メニューを使い、カスタムで任意のメートル数を入力可能にする。
GPS_DISTANCE_OPTIONS = "".join(
    f'<option value="{meters}"{" selected" if meters == 2000 else ""}>{label}</option>'
    for meters, label in [(100,"100 m"),(250,"250 m"),(500,"500 m"),(1000,"1 km"),
                          (2000,"2 km"),(5000,"5 km"),(10000,"10 km"),(20000,"20 km"),(50000,"50 km")]
) + '<option value="custom" data-i18n="gpsCustom">カスタム</option>'
ANDROID_GPS_DIALOG = ANDROID_GPS_DIALOG.replace("__GPS_DISTANCE_OPTIONS__", GPS_DISTANCE_OPTIONS)

ANDROID_GPS_SCRIPT = """
Object.assign(messages.ja,{
 gpsTitle:'現在地から範囲指定',gpsHelp:'現在地を中心に、地図の横幅と縦幅を指定します。',
 gpsWidth:'横幅（東西）',gpsHeight:'縦幅（南北）',gpsCustom:'カスタム',gpsSizeNote:'カスタムは各10〜50,000m。広い範囲はズームレベルを下げてください。',
 gpsApply:'現在地を取得して設定',gpsWaiting:'位置情報の許可を確認し、現在地を取得中…（最大45秒）',
 gpsDimensions:'横幅と縦幅を10〜50,000mの整数で入力してください。',
 gpsUnavailable:'この端末ではGPSを利用できません。',gpsDisabled:'端末の位置情報をONにして、もう一度お試しください。',
 gpsPermission:'正確な位置情報の許可が必要です。必要に応じて端末のアプリ設定で変更してください。',
 gpsTimeout:'現在地を取得できませんでした。空の開けた場所で再度お試しください。',
 gpsFailed:'GPSの取得に失敗しました。',gpsInterrupted:'現在地の取得を中断しました。',gpsBusy:'別の処理中です。終了してからお試しください。',
 gpsRegion:'指定範囲が現在の国・地域または背景地図の対象外です。地図を変更するか範囲を調整してください。',
 gpsLocal:'指定範囲に読み込み済みの航空写真がありません。フォルダーまたは範囲を確認してください。',
 gpsBoundary:'日付変更線や極付近をまたぐ範囲は指定できません。範囲を小さくしてください。',
 gpsSuccess:(w,h,a)=>`現在地を中心に横${w}m × 縦${h}mの範囲を設定しました（測位精度 約${a}m）。`
});
Object.assign(messages.en,{
 gpsTitle:'Area around current location',gpsHelp:'Set the width and height of a map centered on your current location.',
 gpsWidth:'Width (east–west)',gpsHeight:'Height (north–south)',gpsCustom:'Custom',gpsSizeNote:'Custom values: 10–50,000 m each. Use a lower zoom level for larger areas.',
 gpsApply:'Get location and set area',gpsWaiting:'Checking location permission and getting your location… (up to 45 seconds)',
 gpsDimensions:'Enter whole-meter dimensions from 10 to 50,000.',
 gpsUnavailable:'GPS is unavailable on this device.',gpsDisabled:'Turn on device location and try again.',
 gpsPermission:'Precise location permission is required. Change it in the app settings if necessary.',
 gpsTimeout:'No GPS fix obtained. Try again with a clear view of the sky.',
 gpsFailed:'Unable to get GPS location.',gpsInterrupted:'Location request interrupted.',gpsBusy:'Another operation is running. Try again when it finishes.',
 gpsRegion:'The area is outside the selected region or map source. Change the map or adjust the area.',
 gpsLocal:'No imported imagery intersects this area. Check the folder or dimensions.',
 gpsBoundary:'Areas crossing the date line or near the poles are unsupported. Reduce the dimensions.',
 gpsSuccess:(w,h,a)=>`Area around current location set: ${w} m wide × ${h} m high (location accuracy about ${a} m).`
});
const gpsEl=id=>document.getElementById(id);
const gpsDialog=gpsEl('androidGpsDialog');
let gpsRequestId=0,gpsDimensions=null,gpsWatchdog=null;
// WGS84の局所曲率半径を使用。中心緯度で東西方向の経度幅を求める。
// 表示と出力座標を共通の小数6桁に揃え、日付変更線・Web Mercatorの限界を超えない。
function gpsValidDimensions(w,h){
 return [w,h].every(v=>Number.isInteger(v)&&v>=10&&v<=50000);
}
function gpsArea(lat,lon,w,h){
 if(![lat,lon].every(Number.isFinite)||!gpsValidDimensions(w,h)||Math.abs(lat)>=85||Math.abs(lon)>180)return null;
 const rad=Math.PI/180, a=6378137, e2=0.0066943799901413165;
 const phi=lat*rad, q=1-e2*Math.sin(phi)**2;
 const meridian=a*(1-e2)/q**1.5, prime=a/Math.sqrt(q);
 const dy=h/(2*meridian*rad), dx=w/(2*prime*Math.cos(phi)*rad);
 const area=[lat-dy,lon-dx,lat+dy,lon+dx];
 if(area[0]<-85||area[2]>85||area[1]<-180||area[3]>180)return null;
 return area.map(v=>Number(v.toFixed(6)));
}
function gpsMessage(key){
 gpsEl('androidGpsStatus').textContent=key?t(key):'';
}
function gpsLoading(active){
 for(const id of ['androidGpsWidthPreset','androidGpsHeightPreset','androidGpsWidth','androidGpsHeight','androidGpsApply'])gpsEl(id).disabled=active;
}
// Androidから結果が届かない場合も、画面側の制限時間で入力を必ず復帰させる。
function gpsResetRequest(){
 const id=gpsRequestId;
 gpsRequestId=0;gpsDimensions=null;
 if(gpsWatchdog!==null)clearTimeout(gpsWatchdog);
 gpsWatchdog=null;gpsLoading(false);
 return id;
}
function gpsDimension(axis){
 const preset=gpsEl('androidGps'+axis+'Preset'),custom=gpsEl('androidGps'+axis);
 return Number(preset.value==='custom'?custom.value:preset.value);
}
for(const axis of ['Width','Height']){
 const preset=gpsEl('androidGps'+axis+'Preset'),custom=gpsEl('androidGps'+axis);
 preset.onchange=()=>{
  custom.hidden=preset.value!=='custom';
  if(custom.hidden)custom.value=preset.value;
 };
}
function gpsBuildRunning(){return running||buildSubmitting||phoneLogData.running}
function androidGpsAvailable(available){
 gpsEl('androidGpsOpen').hidden=!available;
}
gpsEl('androidGpsOpen').onclick=()=>{
 if(gpsDialog.open)return;
 gpsEl('androidGpsNotice').hidden=true;gpsMessage(gpsBuildRunning()?'gpsBusy':'');
 gpsDialog.showModal();
};
gpsEl('androidGpsCancel').onclick=()=>gpsDialog.close();
gpsDialog.addEventListener('close',()=>{
 const id=gpsResetRequest();
 if(id)location.href='at5app://cancel-gps?id='+id;
});
gpsEl('androidGpsApply').onclick=()=>{
 if(gpsRequestId)return;
 if(gpsBuildRunning()){gpsMessage('gpsBusy');return;}
 const w=gpsDimension('Width'),h=gpsDimension('Height');
 if(!gpsValidDimensions(w,h)){gpsMessage('gpsDimensions');return;}
 gpsDimensions=[w,h];gpsRequestId=1+Math.floor(Math.random()*2000000000);
 gpsLoading(true);gpsMessage('gpsWaiting');
 const id=gpsRequestId;
 gpsWatchdog=setTimeout(()=>{
  if(gpsRequestId!==id)return;
  gpsResetRequest();gpsMessage('gpsTimeout');
  location.href='at5app://cancel-gps?id='+id;
 },50000);
 location.href='at5app://gps?id='+id;
};
function androidGpsResult(id,error,fix){
 if(id!==gpsRequestId||!gpsDialog.open||!gpsDimensions)return;
 const [w,h]=gpsDimensions;gpsResetRequest();
 if(error){gpsMessage(error);return;}
 if(gpsBuildRunning()){gpsMessage('gpsBusy');return;}
 if(!Array.isArray(fix)||fix.length!==3||!fix.every(Number.isFinite)||fix[2]<=0){gpsMessage('gpsFailed');return;}
 const area=gpsArea(fix[0],fix[1],w,h);
 if(!area||!valid(area)){gpsMessage('gpsBoundary');return;}
 const info=selectedSource();
 if(!plausibleArea(baseMapBox.value,area)||(info.restricted_bounds&&!withinBounds(area,info.restricted_bounds))){
  gpsMessage('gpsRegion');return;
 }
 if(localSelected()&&(!localPreview||!localIntersects(area,localPreview.bounds))){
  gpsMessage('gpsLocal');return;
 }
 // 通常の範囲選択と同じ処理で、赤い枠、概算容量、保存される範囲を同期する。
 if(selectMode)toggleSelection();
 gpsDialog.close();
 showPhoneView('map');
 setBox(area,true,true);
 const notice=gpsEl('androidGpsNotice');notice.textContent=t('gpsSuccess',w,h,Math.ceil(fix[2]));notice.hidden=false;
}

"""

def render_mobile(geo_enabled=False, locale_diagnostic=""):
    # 認証付きローカルページにだけアプリ専用操作を追加する。
    html = ui.render_html().replace(
        '@media (max-width:600px), (max-width:1100px) and (max-height:600px) and (orientation:landscape){',
        '@media all{',1)
    html = html.replace("Boolean(phoneMedia?.matches)", "true")
    # 版番号はヘッダーに残し、更新操作だけ言語選択から離れた独立行にする。
    html = html.replace('<button id="versionUpdate" class="version-link" type="button" disabled><span class="version">v__TOOL_VERSION__</span><span id="versionNotice" class="version-notice" hidden></span></button>'.replace("__TOOL_VERSION__", ui.TOOL_VERSION),
                        '<span class="version">v'+ui.TOOL_VERSION+'</span>', 1)
    html = html.replace('</header>', '</header><button type="button" id="versionUpdate" class="android-update-row" hidden disabled><span id="versionNotice" hidden></span></button>', 1)
    html = html.replace('</style>', '.android-update-row{background:#e8f6ec;color:#175b2b;border:0;border-bottom:1px solid #b9d9bf;border-radius:0;min-height:44px;flex-shrink:0;padding:8px 12px;font-size:14px;text-align:center;white-space:normal;overflow-wrap:anywhere}</style>', 1)
    html = html.replace(" el.hidden=!newerVersion;", " el.hidden=!newerVersion;document.getElementById('versionUpdate').hidden=!newerVersion;requestAnimationFrame(()=>map.invalidateSize());", 1)
    html = html.replace("el.textContent=newerVersion?(language==='ja'?'新版 v':'New version v')+newerVersion:'';",
                        "el.textContent=newerVersion?(language==='ja'?'新版 v'+newerVersion+' が利用可能です　更新':'New version v'+newerVersion+' available · Update'):'';", 1)
    html = html.replace("document.getElementById('versionUpdate').onclick=openPackageUpdate;",
                        "document.getElementById('versionUpdate').onclick=()=>{if(newerVersion&&!running&&!buildSubmitting&&!phoneLogData.running)location.href='at5app://update?version='+encodeURIComponent(newerVersion)+'&lang='+language;else if(newerVersion)alert(language==='ja'?'地図作成が終わってから更新してください。':'Wait until map creation finishes.');};",1)

    # ライブラリを初期化できない端末でもオンライン地図は使用できる。
    if not geo_enabled:
        html = html.replace('<option value="LOCAL">ローカル画像（全地域）</option>', '')
        html = html.replace('<option value="local_imagery">ローカル航空写真 / GeoTIFF</option>', '')
    html = html.replace('<input id="localFolder"', '<input readonly id="localFolder"', 1)
    html = html.replace('https://unpkg.com/leaflet@1.9.4/dist/leaflet.css','/assets/leaflet.css')
    html = html.replace('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js','/assets/leaflet.js')
    html = html.replace('<style>','<style>\n#browseOutput,#imcPanel,#seabathyPanel{display:none!important} #copyTo{font-size:12px} #backend option:not([value="native"]){display:none}',1)
    # スマホではツールチップだけに頼らず、出力先欄の直下にSDカードへの配置方法を常時表示。
    html = html.replace('<input id="copyTo"','<input readonly aria-describedby="androidOutputNotice" id="copyTo"',1)
    html = html.replace('<button class="phone-only phone-help" type="button" data-phone-help="copyTo" data-help-label="outputLabel" aria-haspopup="dialog">?</button>', '', 1)
    html = html.replace('<label for="backend"', '<p id="androidOutputNotice" class="note warning" data-i18n="outputTip">ZIPの保存先は任意です。魚探で使用する場合はZIPを展開し、SDカード直下の ShadedRelief フォルダーにAT5一式を配置してください。別のフォルダーでは地図が表示されない場合があります。</p>\n<label for="backend"',1)
    html = html.replace('</style>', '#androidOutputNotice{padding:8px 10px;margin:4px 0 8px;border-radius:4px;color:#754500;overflow-wrap:anywhere}</style>',1)
    html = html.replace('<div class="actions"><button id="openAt5Viewer"', '<div class="actions"><button type="button" id="androidExport">Export ZIP</button></div>\n<div class="actions"><button id="openAt5Viewer"',1)
    # GPSの有無はネイティブ側で確認してからボタンを表示する。
    html = html.replace('<p id="phoneRangeHint"', '<button id="androidGpsOpen" type="button" data-i18n="gpsTitle" hidden>現在地から範囲指定</button><p id="phoneRangeHint"', 1)
    html = html.replace('<div id="map"></div>', ANDROID_GPS_DIALOG + '\n<div id="map"></div>', 1)
    html = html.replace('<p id="phoneRangeHint" class="note" aria-live="polite"></p>', '<p id="phoneRangeHint" class="note" aria-live="polite"></p><p id="androidGpsNotice" class="note" role="status" hidden></p>', 1)
    html = html.replace('</style>', '.gps-dimensions{display:grid;grid-template-columns:1fr 1fr;gap:10px} .gps-dimensions>div{min-width:0} .gps-dimensions select{min-height:44px;font-size:16px} .gps-dimensions input{margin-top:6px} #androidGpsNotice{flex-basis:100%;margin:0;font-size:12px} </style>',1)
    # 同一HTMLの全機能は残し、アプリの実行条件だけを限定する。
    script = ("" if geo_enabled else "delete providerMaps.local_imagery; delete providers.regions.LOCAL;\n") + """

Object.assign(messages.ja,{phoneBuildNote:'端末内で変換し、ログ画面へ結果を表示します。変換中はアプリを開いていてください。',outputLabel:'アプリ内の保存先（固定）',outputTip:'ZIPの保存先は任意です。魚探で使用する場合はZIPを展開し、SDカード直下の ShadedRelief フォルダーにAT5一式を配置してください。別のフォルダーでは地図が表示されない場合があります。',openAt5Viewer:'既存AT5を開く（端末のファイル）',seaHelp:'地図名は英字を含む24文字以内。同名地図の置換には確認が必要です。',seaBuildNotes:'作成後にAT5をZIPで書き出せます。'});
Object.assign(messages.en,{phoneBuildNote:'Builds on this device. Keep the app open during conversion.',outputLabel:'App chart storage (fixed)',outputTip:'You can save the ZIP anywhere. To use the map on your fish finder, extract the ZIP and place all AT5 files in the ShadedRelief folder at the root of its SD card. Maps in other folders may not be displayed.',openAt5Viewer:'Open AT5 from device'});
document.getElementById('backend').querySelectorAll('option:not([value="native"])').forEach(x=>x.remove());
document.getElementById('openAt5Viewer').onclick=()=>{location.href='at5app://import'};
document.getElementById('androidExport').onclick=()=>{location.href='at5app://export'};
function updateAndroidText(){document.getElementById('androidExport').textContent=language==='ja'?'AT5をZIPで保存':'Export AT5 ZIP';}
document.getElementById('language').addEventListener('change',updateAndroidText);updateAndroidText();
async function checkAndroidViewer(){try{const j=await(await fetch('/app-viewer')).json();if(j.url)location.href=j.url;}catch(e){}}
setInterval(()=>{updateAndroidText();checkAndroidViewer()},1500);
"""
    if geo_enabled:
        script += """
Object.assign(messages.ja,{localFolderLabel:'取り込んだ航空写真フォルダー（アプリ内）',localRequired:'参照からGeoTIFFフォルダーを取り込んでください。',clearAndroidImagery:'取り込んだ画像を削除'});
Object.assign(messages.en,{localFolderLabel:'Imported imagery (app storage)',localRequired:'Import a GeoTIFF folder using Browse.',clearAndroidImagery:'Remove imported imagery'});
document.getElementById('browseLocal').onclick=()=>{location.href='at5app://imagery'};
const clearImagery=document.createElement('button');
clearImagery.type='button';clearImagery.dataset.i18n='clearAndroidImagery';clearImagery.textContent=t('clearAndroidImagery');
clearImagery.onclick=()=>{if(confirm(language==='ja'?'アプリ内の航空写真コピーを削除します。元の画像は削除されません。':'Remove the app copy? Original imagery is not deleted.'))location.href='at5app://clear-imagery'};
document.getElementById('localImageryPanel').appendChild(clearImagery);
async function androidImageryChanged(path){
  localFolder.value=path;
  localFolder.oninput();
  if(path){await loadLocal();}else{persist();}
}
"""
    if locale_diagnostic:
        # 検証APKのみ。ログタブで取得値を確認でき、外部通信も設定変更も行わない。
        html = html.replace('<p id="phoneLogStatus"', '<pre id="androidLocaleDiagnostic">'
                            + escape(locale_diagnostic) + '</pre><pre id="androidLocaleLive"></pre><p id="phoneLogStatus"', 1)
        html = html.replace('</style>', '#androidLocaleDiagnostic,#androidLocaleLive{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.35 monospace;margin:0;flex-shrink:0;padding:6px;background:#eff4f6;color:#173c58;border-radius:4px;user-select:text}</style>', 1)
        script += r"""
let androidDiagnosticLayout='';
function androidLocaleLayout(value){androidDiagnosticLayout=value;refreshAndroidLocaleDiagnostic()}
function refreshAndroidLocaleDiagnostic(){
  const el=document.getElementById('androidLocaleLive');
  el.textContent='Browser: '+navigator.language+' / '+(navigator.languages||[]).join(',')
    +'\nUI language / region: '+language+' / '+mapCountryBox.value
    +'\nUI source: '+baseMapBox.value
    +'\n'+androidDiagnosticLayout;
}
document.getElementById('phoneLogTab').addEventListener('click',refreshAndroidLocaleDiagnostic);
"""
    # applyLanguage()は非同期設定読込後に実行されるため、この時点で翻訳を差し替える。
    return html.replace("</script>\n</body>",script+ANDROID_GPS_SCRIPT+"\n</script>\n</body>")


class Handler(ui.Handler):
    def authorized(self):
        host = "127.0.0.1:"+str(self.server.server_port)
        return (self.headers.get("Host") == host and
                any(x.strip()=="at5session="+token for x in self.headers.get("Cookie","").split(";")))

    def send_body(self, data, kind):
        self.send_response(200)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlsplit(self.path)
        if u.path == "/start" and parse_qs(u.query).get("key")==[token]:
            self.send_response(303)
            self.send_header("Set-Cookie",f"at5session={token}; Path=/; HttpOnly; SameSite=Strict")
            self.send_header("Location","/")
            self.end_headers()
            return
        if not self.authorized():
            self.send_error(403); return
        if u.path == "/":
            self.send_body(render_mobile(app.geo_enabled, app.locale_diagnostic).encode(),"text/html; charset=utf-8")
        elif u.path == "/app-viewer":
            with app.lock:
                target = app.viewer_url if app.viewer_pending and not app.running and app.result=="buildDone" else ""
                if target: app.viewer_pending=False
            self.send_json(200,{"url":target})
        elif u.path.startswith("/viewer/"):
            match = re.fullmatch(r"/viewer/([0-9a-f]{32})/([A-Za-z0-9_./-]+)",u.path)
            if not match:
                self.send_error(404); return
            root = app.viewers / match[1]
            p = (root / match[2]).resolve()
            if not p.is_relative_to(root.resolve()) or not p.is_file():
                self.send_error(404); return
            self.send_body(p.read_bytes(),mimetypes.guess_type(p)[0] or "application/octet-stream")
        elif u.path.startswith("/assets/"):
            p = (Path(__file__).parent / "leaflet" / u.path.removeprefix("/assets/")).resolve()
            root = (Path(__file__).parent / "leaflet").resolve()
            if not p.is_relative_to(root) or not p.is_file():
                self.send_error(404); return
            self.send_body(p.read_bytes(),mimetypes.guess_type(p)[0] or "application/octet-stream")
        elif u.path in ("/state","/log","/version-check") or u.path.startswith("/local-preview/") or ui.preview_source_for_path(u.path):
            super().do_GET()
        else:
            self.send_error(404)

    def do_POST(self):
        origin = "http://127.0.0.1:"+str(self.server.server_port)
        if not self.authorized() or self.headers.get("Origin") != origin:
            self.send_error(403); return
        path = urlsplit(self.path).path
        if path not in ("/state","/build","/chart-conflicts","/local-imagery-preview"):
            self.send_error(403); return
        try:
            n = int(self.headers.get("Content-Length","0"))
            if not 0<n<65536: raise ValueError("Invalid request length")
            data = json.loads(self.rfile.read(n))
            if path=="/state":
                self.send_json(200,app.save(data))
            elif path=="/chart-conflicts":
                self.send_json(200,ui.output_chart_check(app.build_data(data)))
            elif path=="/local-imagery-preview":
                self.send_json(200,app.scan_local(data))
            else:
                app.start_build(data)
                self.send_json(202,{"started":True})
        except Exception as exc:
            self.send_json(400,{"error":str(exc)})


def publish_android_stage(work, destination):
    """Androidのアプリ専用作業領域ではハードリンクを使わず確定する。"""
    # 排他的に出力名を予約し、既存ファイルを上書きしない。
    # 同一ファイルシステム内の検証済みデータをリネームする。
    # ビルドは単一ワーカーで、確定前の作業ファイルを外部に公開しない。
    with destination.open("xb"):
        pass
    try:
        os.replace(work, destination)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def set_locale_diagnostic(state, native):
    """初回HTMLの取得前の状態を記録し、WebViewが表示した値との比較に使う。"""
    state.locale_diagnostic = ""
    if native:
        saved = state.read_saved()
        state.locale_diagnostic = (
            native + f"\nPython device: {state.device_language}-{state.device_country}"
            + f"\nSettings file: {ui.STATE_FILE.is_file()}"
            + f"\nInitial state: {saved['language']} / {saved['baseMap']}"
            + f" (explicit={saved['languageExplicit']})"
        )


def start(folder, device_language="", device_country="", updates_enabled=False, locale_diagnostic=""):
    global server, app, base
    if server:
        app.set_device_locale(device_language, device_country)
        set_locale_diagnostic(app, locale_diagnostic)
        return base+"/start?key="+token
    directory = Path(folder).resolve()
    ui.STATE_DIR = directory / "settings"
    ui.STATE_FILE = ui.STATE_DIR / "range-ui-state.json"
    ui.DEFAULT_COPY_TO = str(directory / "charts")
    os.environ["AT5_APP_WORK_DIR"] = str(directory / "work")
    # AndroidのPython標準SSL証明書を端末依存にしない。
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
    at5_native.encode_bc1 = encode_bc1
    at5_native.publish_stage = publish_android_stage
    from PIL import Image
    if len(encode_bc1(Image.new("RGB",(256,256))))!=32768:
        raise RuntimeError("Android BC1 encoder check failed")
    app = MobileState(directory, device_language, device_country)
    set_locale_diagnostic(app, locale_diagnostic)
    ui.state = app
    server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
    base = "http://127.0.0.1:"+str(server.server_port)
    # 開発APKは別のパッケージID・署名であり、正式APKでは上書き更新できない。
    if updates_enabled:
        server.version_check = ReleaseCheck(ui.TOOL_VERSION, "android")
        server.version_check.start()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return base+"/start?key="+token


def list_charts():
    return json.dumps(app.chart_names())


def prepare_export(name):
    validate_chart_name(name)
    with app.io_lock:
        if app.running:
            raise RuntimeError("Build in progress")
        files = chart_snapshot(app.charts,name)
        if not any(p.lower().endswith(".at5") for p in files):
            raise ValueError("Chart not found")
        folder = app.folder / "export"
        folder.mkdir(exist_ok=True)
        target = folder / (name+"-"+secrets.token_hex(8)+".zip")
        try:
            with zipfile.ZipFile(target,"w",zipfile.ZIP_STORED,allowZip64=True) as archive:
                for filename in sorted(files):
                    archive.write(app.charts/filename,"ShadedRelief/"+filename)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return str(target)


def import_viewer(paths_json):
    paths = [Path(p) for p in json.loads(paths_json)]
    with app.io_lock:
        if app.running:
            raise RuntimeError("Build in progress")
        if not paths or any(not p.is_file() or p.suffix.lower()!=".at5" for p in paths):
            raise ValueError("Select AT5 files of a single chart")
        return base+app.make_viewer(ui.chart_selection(paths))

# Java側のSAFコピー管理。フォルダー名はPythonが生成し、HTTPから任意パスを読ませない。
def begin_imagery_import():
    return app.begin_imagery_import()


def cancel_imagery_import():
    app.cancel_imagery_import()


def finish_imagery_import():
    return app.finish_imagery_import()


def clear_imagery():
    app.clear_imagery()


def download_update(version, cancelled):
    """ネイティブのユーザー確認後だけ、公開APKをアプリ専用領域へ保存する。"""
    with app.io_lock, app.lock:
        checker = getattr(server, "version_check", None)
        if not checker or app.running or app.updating or app.imagery_pending:
            raise RuntimeError("Update unavailable or another operation is running")
        app.updating = True
    try:
        asset = checker.confirm(version)
        return str(download_package(asset, app.folder / "updates", cancelled.get))
    except BaseException:
        finish_update()
        raise


def finish_update():
    with app.lock:
        app.updating = False
