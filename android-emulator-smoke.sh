#!/usr/bin/env bash
set -euo pipefail
mkdir -p android-smoke
trap 'adb logcat -d > android-smoke/logcat.txt || true; adb exec-out screencap -p > android-smoke/screen.png || true' EXIT
apk="$(find apk -name '*.apk' -print -quit)"
test -n "$apk"
adb install "$apk"
if [[ "${AT5_TEST_GPS:-0}" == 1 ]]; then
    # 検証専用エミュレーターにだけ既知の地図範囲を設定する。権限は実際のダイアログで許可する。
    package=org.at5mapbuilder.mobile.test
    adb shell cmd location set-location-enabled true
    adb shell run-as "$package" mkdir -p files/settings
    printf '%s' '{"baseMap":"standard","bbox":[35.14,139.13,35.33,139.59],"language":"ja"}' |
        adb shell "run-as $package sh -c 'cat > files/settings/range-ui-state.json'"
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
if [[ "${AT5_TEST_GPS:-0}" == 1 ]]; then
    # Androidの実際のWebViewをタップし、GPS_PROVIDERに架空の座標を注入する。
    tap_text() {
        local file="$1" label="$2" xy
        xy=$(python - "$file" "$label" <<'PY'
import re, sys, xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter("node"):
    if sys.argv[2] in (n.get("text"), n.get("content-desc"), n.get("resource-id", "").split("/")[-1]):
        x1,y1,x2,y2=map(int,re.findall(r"\d+",n.get("bounds")))
        print((x1+x2)//2,(y1+y2)//2)
        break
else: raise SystemExit("Button not found: "+sys.argv[2])
PY
)
        adb shell input tap $xy
    }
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
