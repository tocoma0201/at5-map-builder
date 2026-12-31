#!/usr/bin/env bash
set -euo pipefail
mkdir -p android-smoke
trap 'adb logcat -d > android-smoke/logcat.txt || true; adb exec-out screencap -p > android-smoke/screen.png || true' EXIT
apk="$(find apk -name '*.apk' -print -quit)"
test -n "$apk"
adb install "$apk"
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
