#!/usr/bin/env bash
set -euo pipefail
mkdir -p android-smoke
trap 'adb logcat -d > android-smoke/logcat.txt || true; adb exec-out screencap -p > android-smoke/screen.png || true' EXIT
apk="$(find apk -name '*.apk' -print -quit)"
test -n "$apk"
package=org.at5mapbuilder.mobile.test
if [[ "${AT5_TEST_LOCALE_LAYOUT:-0}" == 1 ]]; then
    # アプリ個別の言語ではなく、端末本体の言語・地域を設定する。
    # 専用のGoogle APIsエミュレーターだけで実行する。設定値と実際の構成を両方検証。
    adb root
    adb wait-for-device
    adb shell settings --user 0 put system system_locales ja-JP
    adb shell setprop persist.sys.locale ja-JP
    adb reboot
    timeout 180 adb wait-for-device
    for attempt in $(seq 1 90); do
        if [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]; then break; fi
        if [[ "$attempt" == 90 ]]; then echo "Emulator did not reboot"; exit 1; fi
        sleep 2
    done
    adb shell input keyevent 82
    adb shell am get-config > android-smoke/system-config.txt
    grep -Eq '(^|[- ,])ja-rJP([- ,]|$)|(^|[- ,])b\+ja\+JP([- ,]|$)' android-smoke/system-config.txt
fi
adb install "$apk"
if [[ "${AT5_TEST_LOCALE_LAYOUT:-0}" == 1 ]]; then
    adb shell cmd locale get-app-locales "$package" --user 0 > android-smoke/app-locales.txt
    grep -Eq '\[\][[:space:]]*$' android-smoke/app-locales.txt
    # 保存済み設定がない初回起動を確認する（本体ロケール以外を注入しない）。
    adb shell pm clear "$package"
    if adb shell run-as "$package" test -f files/settings/range-ui-state.json; then
        echo "Unexpected saved settings"; exit 1
    fi
fi
if [[ "${AT5_TEST_GPS:-0}" == 1 ]]; then
    # 検証専用エミュレーターにだけ既知の地図範囲を設定する。権限は実際のダイアログで許可する。
    adb shell cmd location set-location-enabled true
    if [[ "${AT5_TEST_LOCALE_LAYOUT:-0}" != 1 ]]; then
        adb shell run-as "$package" mkdir -p files/settings
        printf '%s' '{"baseMap":"standard","bbox":[35.14,139.13,35.33,139.59],"language":"ja","languageExplicit":true}' |
        adb shell "run-as $package sh -c 'cat > files/settings/range-ui-state.json'"
    fi
fi
adb shell am start -W -n org.at5mapbuilder.mobile.test/org.at5mapbuilder.mobile.MainActivity
# WebViewのPython起動・Leaflet読み込み・ローカルHTTP応答を確認する。
for attempt in $(seq 1 30); do
    adb shell uiautomator dump /sdcard/at5-ui.xml >/dev/null 2>&1 || true
    adb pull /sdcard/at5-ui.xml android-smoke/map.xml >/dev/null 2>&1 || true
    if grep -q 'AT5' android-smoke/map.xml && grep -Eq 'text="(Menu|メニュー)"|content-desc="(Menu|メニュー)"' android-smoke/map.xml; then
        echo "Builder WebView available"
        break
    fi
    if [ "$attempt" = 30 ]; then echo "Builder UI not available"; exit 1; fi
    sleep 2
done
if [[ "${AT5_TEST_GPS:-0}" == 1 || "${AT5_TEST_LOCALE_LAYOUT:-0}" == 1 ]]; then
    # 実際のUIからボタン・選択欄をタップする。
    tap_text() {
        local file="$1" label="$2" xy
        xy=$(python - "$file" "$label" <<'PY'
import re, sys, xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter("node"):
    if sys.argv[2] in (n.get("text"), n.get("content-desc"), n.get("resource-id", "").split("/")[-1]):
        x1,y1,x2,y2=map(int,re.findall(r"\d+",n.get("bounds")))
        if x2<=x1 or y2<=y1:
            continue
        print((x1+x2)//2,(y1+y2)//2)
        break
else: raise SystemExit("Visible clickable button not found: "+sys.argv[2])
PY
)
        adb shell input tap $xy
    }
fi
if [[ "${AT5_TEST_LOCALE_LAYOUT:-0}" == 1 ]]; then
    # 初回状態を日本語に自動設定し、WebViewの実際の境界がシステムバーの内側にあることを検査。
    # Leafletの描画直後ではGPS可否通知がまだ到着していないことがある。
    for attempt in $(seq 1 15); do
        if grep -q '現在地から範囲指定' android-smoke/map.xml; then break; fi
        if [ "$attempt" = 15 ]; then echo "GPS button did not become available"; cat android-smoke/map.xml; exit 1; fi
        sleep 2
        adb shell uiautomator dump /sdcard/at5-ui.xml
        adb pull /sdcard/at5-ui.xml android-smoke/map.xml
    done
    adb shell wm size > android-smoke/display-size.txt
    python - <<'PYTEST'
import re, xml.etree.ElementTree as ET
nodes=list(ET.parse("android-smoke/map.xml").iter("node"))
web=next(n for n in nodes if n.get("class")=="android.webkit.WebView")
x1,y1,x2,y2=map(int,re.findall(r"\d+",web.get("bounds")))
height=int(re.findall(r"\d+x(\d+)",open("android-smoke/display-size.txt").read())[-1])
assert y1>0 and y2<height, (web.get("bounds"),height)
print("WebView is inside both system bars:",web.get("bounds"))
PYTEST
    adb logcat -d -s AT5Locale:I > android-smoke/locale-log.txt
    grep -Fq 'System locale: ja-JP' android-smoke/locale-log.txt
    adb exec-out screencap -p > android-smoke/japanese-insets.png
    # 説明書用に実際のタブ操作で各画面を撮影する。撮影後は地図へ戻す。
    capture_tabs() {
        local lang="$1" map="$2" menu="$3" log="$4" menu_title="$5" log_title="$6" xml="$7"
        sleep 4
        adb exec-out screencap -p > "android-smoke/manual-$lang-map.png"
        tap_text "$xml" "$menu"
        sleep 2
        adb shell uiautomator dump /sdcard/at5-manual.xml
        adb pull /sdcard/at5-manual.xml "android-smoke/manual-$lang-menu.xml"
        grep -Fq "$menu_title" "android-smoke/manual-$lang-menu.xml"
        adb exec-out screencap -p > "android-smoke/manual-$lang-menu.png"
        tap_text "android-smoke/manual-$lang-menu.xml" "$log"
        sleep 2
        adb shell uiautomator dump /sdcard/at5-manual.xml
        adb pull /sdcard/at5-manual.xml "android-smoke/manual-$lang-log.xml"
        grep -Fq "$log_title" "android-smoke/manual-$lang-log.xml"
        adb exec-out screencap -p > "android-smoke/manual-$lang-log.png"
        tap_text "android-smoke/manual-$lang-log.xml" "$map"
        sleep 2
        adb shell uiautomator dump /sdcard/at5-manual.xml
        adb pull /sdcard/at5-manual.xml "$xml"
    }
    capture_tabs ja '地図' 'メニュー' 'ログ' '国・地域' '実行ログ' android-smoke/map.xml
    # 言語欄を操作する前に、初回の国・背景地図と範囲を確認する。
    # WebViewの選択欄は選択値をアクセシビリティXMLに出さないため、
    # 表示中の範囲をそのまま「地図に反映」して保存された背景地図を検査。
    tap_text android-smoke/map.xml 'メニュー'
    sleep 2
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/initial-menu.xml
    # 小さい画面では「地図に反映」が下方に隠れる。可視領域にスクロールしてから押す。
    adb shell input swipe 160 480 160 225 400
    sleep 1
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/initial-menu-scrolled.xml
    tap_text android-smoke/initial-menu-scrolled.xml '地図に反映'
    for attempt in $(seq 1 10); do
        if adb shell run-as "$package" cat files/settings/range-ui-state.json > android-smoke/initial-state.json; then break; fi
        if [[ "$attempt" == 10 ]]; then echo "Initial settings were not saved"; exit 1; fi
        sleep 1
    done
    python - <<'PYTEST'
import json
from map_providers import REGIONS
state=json.load(open("android-smoke/initial-state.json"))
assert state["language"]=="ja" and state["languageExplicit"] is False, state
assert state["baseMap"]==REGIONS["JP"]["default_source"], state
assert state["bbox"]==REGIONS["JP"]["default_bbox"], state
print("Fresh install: Japanese language and Japan map verified before any language change")
PYTEST
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/map.xml
    # 言語欄を実際に開く。WebViewのアクセシビリティ名はHTMLのidでなくLanguage。
    tap_text android-smoke/map.xml Language
    sleep 1
    adb shell uiautomator dump /sdcard/at5-language.xml
    adb pull /sdcard/at5-language.xml android-smoke/language-options.xml
    tap_text android-smoke/language-options.xml English
    sleep 2
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/english.xml
    grep -q 'Area around current location' android-smoke/english.xml
    adb shell run-as "$package" cat files/settings/range-ui-state.json > android-smoke/language-state.json
    python - <<'PYTEST'
import json
state=json.load(open("android-smoke/language-state.json"))
assert state["language"]=="en" and state["languageExplicit"] is True
assert state["baseMap"]=="standard", state["baseMap"]
s,w,n,e=state["bbox"]
assert 20<s<n<46 and 122<w<e<154, state["bbox"]
PYTEST
    capture_tabs en Map Menu Log 'Country / region' 'Build log' android-smoke/english.xml
    tap_text android-smoke/english.xml Language
    sleep 1
    adb shell uiautomator dump /sdcard/at5-language.xml
    adb pull /sdcard/at5-language.xml android-smoke/language-options-ja.xml
    tap_text android-smoke/language-options-ja.xml '日本語'
    sleep 2
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/map.xml
    grep -q '現在地から範囲指定' android-smoke/map.xml
    echo "System locale, system bar margins and language selection verified"
fi
if [[ "${AT5_TEST_GPS:-0}" == 1 ]]; then
    tap_text android-smoke/map.xml '現在地から範囲指定'
    sleep 1
    adb shell uiautomator dump /sdcard/at5-gps.xml
    adb pull /sdcard/at5-gps.xml android-smoke/gps-dialog.xml
    tap_text android-smoke/gps-dialog.xml '現在地を取得して設定'
    # 初回の権限画面を省略せず、まず拒否して測位ボタンが再び操作可能になることを確認。
    adb shell uiautomator dump /sdcard/at5-permission.xml
    adb pull /sdcard/at5-permission.xml android-smoke/permission-first.xml
    tap_text android-smoke/permission-first.xml permission_deny_button
    for attempt in $(seq 1 8); do
        adb shell uiautomator dump /sdcard/at5-denied.xml
        adb pull /sdcard/at5-denied.xml android-smoke/gps-denied.xml
        if grep -q '正確な位置情報の許可が必要です' android-smoke/gps-denied.xml; then
            echo "Permission denial returns control to GPS dialog"
            break
        fi
        if [ "$attempt" = 8 ]; then echo "Permission denial did not return to GPS dialog"; exit 1; fi
    done
    tap_text android-smoke/gps-denied.xml '現在地を取得して設定'
    adb shell uiautomator dump /sdcard/at5-permission.xml
    adb pull /sdcard/at5-permission.xml android-smoke/permission-retry.xml
    # 数値の権限付与コマンドで迂回せず、端末UIから正確な位置情報を許可する。
    if grep -q 'permission_location_accuracy_radio_fine' android-smoke/permission-retry.xml; then
        tap_text android-smoke/permission-retry.xml permission_location_accuracy_radio_fine
        adb shell uiautomator dump /sdcard/at5-permission.xml
        adb pull /sdcard/at5-permission.xml android-smoke/permission-retry.xml
    fi
    # 統合測位でもエミュレーターの初期座標ではなく試験座標を取得する。
    adb emu geo fix 139.4 35.2
    tap_text android-smoke/permission-retry.xml permission_allow_foreground_only_button
    echo "Precise location permission granted through Android dialog"
    # デフォルトの2,000m四方が、テスト用の北緯35.2度、東経139.4度を中心に保存されることを確認。
    for attempt in $(seq 1 24); do
        adb emu geo fix 139.4 35.2
        sleep 2
        adb shell run-as "$package" cat files/settings/range-ui-state.json > android-smoke/gps-state.json
        if python - <<'PY'
import json
s,w,n,e=json.load(open("android-smoke/gps-state.json"))["bbox"]
assert abs((s+n)/2-35.2)<1e-5 and abs((w+e)/2-139.4)<1e-5
assert abs((n-s)*110944-2000)<5
assert abs((e-w)*91057-2000)<5
PY
        then
            echo "GPS position and saved area verified"
            break
        fi
        if [ "$attempt" = 24 ]; then
            echo "GPS area was not applied"
            adb shell uiautomator dump /sdcard/at5-gps-result.xml || true
            adb pull /sdcard/at5-gps-result.xml android-smoke/gps-result.xml || true
            adb shell dumpsys location > android-smoke/location.txt || true
            cat android-smoke/gps-state.json
            exit 1
        fi
    done
    # 範囲設定後も通常のメニュー操作を検査できるように最新の地図画面を取得する。
    adb shell uiautomator dump /sdcard/at5-ui.xml
    adb pull /sdcard/at5-ui.xml android-smoke/map.xml
fi
python - <<'PY' > android-smoke/menu-tap.txt
import re, xml.etree.ElementTree as ET
for n in ET.parse("android-smoke/map.xml").iter("node"):
    if n.get("text") in ("Menu","メニュー") or n.get("content-desc") in ("Menu","メニュー"):
        x1,y1,x2,y2=map(int,re.findall(r"\d+",n.get("bounds")))
        print((x1+x2)//2,(y1+y2)//2)
        break
else: raise SystemExit("Menu tab not found")
PY
adb shell input tap $(cat android-smoke/menu-tap.txt)
sleep 2
adb shell uiautomator dump /sdcard/at5-menu.xml
adb pull /sdcard/at5-menu.xml android-smoke/menu.xml
grep -Eq 'Native Python|内製Python|AT5|Zoom|出力ズーム' android-smoke/menu.xml
adb shell pidof org.at5mapbuilder.mobile.test
