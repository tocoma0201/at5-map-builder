"""Actions専用の更新実機テスト。公開リリースや正式署名鍵を使用しない。

patch は使い捨てのActions作業ツリーだけを書き換える。ネットワークの
宛先とWindowsインストーラーの対話モードのみテスト用に差し替える。
生成するパッケージは本番配布しない。
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PORT = 8765
HOST = f"http://127.0.0.1:{PORT}"
PACKAGE = "org.at5mapbuilder.mobile.updatecheck"
SCREENSHOTS = Path(os.environ.get("RUNNER_TEMP", str(ROOT))) / "at5-update-screenshots"


def screenshot_android(name):
    SCREENSHOTS.mkdir(parents=True,exist_ok=True)
    with (SCREENSHOTS/name).open("wb") as f:
        subprocess.run(["adb","exec-out","screencap","-p"],stdout=f,check=True)



def patch_checkout(platform):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Use only in a disposable GitHub Actions checkout")
    p = ROOT / "version_check.py"
    text = p.read_text(encoding="utf-8")
    replacements = {
        'urllib.request.Request(RELEASE_API,': f'urllib.request.Request("{HOST}/release.json",',
        'urllib.request.Request(asset["url"],': f'urllib.request.Request("{HOST}/"+asset["name"],',
    }
    for old, new in replacements.items():
        assert text.count(old) == 1, old
        text = text.replace(old,new)
    p.write_text(text,encoding="utf-8")
    if platform == "windows":
        p = ROOT / "at5_map_builder_ui.py"
        text = p.read_text(encoding="utf-8")
        old = 'subprocess.Popen([str(package)], cwd=package.parent,'
        assert text.count(old)==1
        text=text.replace(old,'subprocess.Popen([str(package), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], cwd=package.parent,')
        # テストブラウザーはPlaywrightが開く。通常のインストーラーの動作は変更しない。
        text=text.replace("    webbrowser.open(url)\n","    # Playwright opens the test browser.\n")
        p.write_text(text,encoding="utf-8")
    else:
        p=ROOT/"packaging/android/app/build.gradle"
        text=p.read_text(encoding="utf-8")
        text=text.replace("applicationId 'org.at5mapbuilder.mobile'",f"applicationId '{PACKAGE}'")
        text=text.replace("            minifyEnabled false","            minifyEnabled false\n            debuggable true")
        p.write_text(text,encoding="utf-8")


def fixture_server(new_package, version):
    # 正式URL・SHA256・サイズの判定は実装どおり。接続先だけlocalhostへ差し替える。
    from version_check import RELEASE_ROOT
    with new_package.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    release = {"tag_name": "v"+version, "draft": False, "prerelease": False,
               "assets": [{"name":new_package.name,"state":"uploaded",
                        "size":new_package.stat().st_size,"digest":"sha256:"+digest,
                        "browser_download_url":f"{RELEASE_ROOT}/download/v{version}/{new_package.name}"}]}
    class Fixture(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=="/release.json":
                data=json.dumps(release).encode()
                self.send_response(200);self.send_header("Content-Length",str(len(data)));self.end_headers()
                self.wfile.write(data)
            elif self.path=="/"+new_package.name:
                import shutil
                self.send_response(200)
                self.send_header("Content-Length",str(new_package.stat().st_size))
                self.end_headers()
                with new_package.open("rb") as f:
                    shutil.copyfileobj(f,self.wfile)
            else:
                self.send_error(404)
    server=ThreadingHTTPServer(("127.0.0.1",PORT),Fixture)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server


def wait_until(getter, timeout=120, label="condition"):
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        result=getter()
        if result:
            return result
        time.sleep(1)
    raise TimeoutError(label)


def run_windows(old,new,current,version):
    # ワークフローが用意した旧版を安全な一時フォルダーへ実際にインストール。
    root=Path(os.environ["RUNNER_TEMP"])/"AT5 update validation"
    subprocess.run([str(old),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART",f"/DIR={root}"],check=True)
    app=root/"app"
    assert (app/"VERSION").read_text().strip()==current
    saved=root/"settings-probe.txt"; saved.write_text("keep me")
    settings=Path(os.environ["LOCALAPPDATA"])/"AT5MapBuilder"
    settings.mkdir(exist_ok=True)
    settings_file=settings/"range-ui-state.json"
    settings_file.write_text(json.dumps({"language":"ja","languageExplicit":True,"at5Prefix":"UpdateProbe"}),encoding="utf-8")
    chart=root/"UpdateProbe_SOURCE_NOTICES.txt";chart.write_bytes(b"keep chart")
    output=Path(os.environ["RUNNER_TEMP"])/"at5-update-ui.log"
    server=fixture_server(new,version)
    process=None
    try:
        with output.open("wb") as f:
            process=subprocess.Popen([str(root/"python/python.exe"),"-X","utf8","-s","at5_map_builder_ui.py"],cwd=app,stdout=f,stderr=subprocess.STDOUT)
        def find_url():
            if process.poll() is not None:
                raise RuntimeError(output.read_text(encoding="utf-8",errors="replace"))
            match=re.search(r"http://127\.0\.0\.1:\d+/",output.read_text(encoding="utf-8",errors="replace"))
            return match[0] if match else None
        url=wait_until(find_url,60,"Windows app startup")
        def request(path,body=None):
            headers={"Content-Type":"application/json","Origin":url.rstrip("/")}
            req=urllib.request.Request(url+path,headers=headers,data=None if body is None else json.dumps(body).encode())
            with urllib.request.urlopen(req,timeout=600) as r:
                return json.load(r)
        assert request("version-check")["newer"]==version
        # 実際のブラウザー画面を使用。確認ダイアログの両言語のレイアウトも保存。
        from playwright.sync_api import sync_playwright
        SCREENSHOTS.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            page=browser.new_page(viewport={"width":1365,"height":768})
            page.goto(url,wait_until="domcontentloaded",timeout=60000)
            page.locator("#versionNotice").wait_for(state="visible",timeout=60000)
            for lang in ("ja","en"):
                page.locator("#language").select_option(lang)
                page.locator("#versionUpdate").click()
                dialog=page.locator("#updateConfirmDialog")
                dialog.wait_for(state="visible")
                box=dialog.bounding_box()
                assert box and box["x"]>=0 and box["y"]>=0 and box["x"]+box["width"]<=1365 and box["y"]+box["height"]<=768
                page.screenshot(path=str(SCREENSHOTS/f"windows-confirm-{lang}.png"))
                page.locator("#updateConfirmCancel").click()
                dialog.wait_for(state="hidden")
                assert (app/"VERSION").read_text().strip()==current
            page.locator("#language").select_option("ja")
            page.locator("#versionUpdate").click()
            with page.expect_response(lambda r:r.url==url+"package-update",timeout=600000) as update:
                page.locator("#updateConfirmOK").click()
            assert update.value.json()["started"]
            browser.close()
        assert process.wait(timeout=30)==0
        wait_until(lambda:(app/"VERSION").is_file() and (app/"VERSION").read_text().strip()==version,
                   180,"new installer updates installed VERSION")
        # 新しい版のPythonが利用可能になるまで待つ。インストーラーのファイル置換完了も確認。
        def usable():
            r=subprocess.run([str(root/"python/python.exe"),"-s","-c",
                              f"import at5_map_builder_ui as u; assert u.TOOL_VERSION=={version!r}"],
                             cwd=app,capture_output=True)
            return r.returncode==0
        wait_until(usable,120,"new Windows runtime")
        assert saved.read_text()=="keep me" and chart.read_bytes()==b"keep chart"
        assert json.loads(settings_file.read_text())["at5Prefix"]=="UpdateProbe"
        print("Windows: real download, installer launch, updated version, settings and chart preservation OK")
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
        server.shutdown();server.server_close()


def adb(*args,input=None,check=True):
    return subprocess.run(["adb",*args],input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=check).stdout.decode("utf-8",errors="replace")


def dump_ui():
    # 古い画面のXMLを誤って参照しない。
    adb("shell","rm","-f","/sdcard/at5-update-ui.xml",check=False)
    adb("shell","uiautomator","dump","/sdcard/at5-update-ui.xml",check=False)
    try:
        return ET.fromstring(adb("shell","cat","/sdcard/at5-update-ui.xml"))
    except (ET.ParseError,subprocess.CalledProcessError):
        return None


def tap(predicate,label,timeout=90):
    def locate():
        tree=dump_ui()
        if tree is None:return None
        for node in tree.iter("node"):
            value=(node.get("text","")+" "+node.get("content-desc","")).strip()
            if predicate(value,node):
                bounds=list(map(int,re.findall(r"\d+",node.get("bounds",""))))
                if len(bounds)==4 and bounds[2]>bounds[0] and bounds[3]>bounds[1]:
                    return bounds
        return None
    x1,y1,x2,y2=wait_until(locate,timeout,label)
    adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
    time.sleep(1)


def installed_version():
    m=re.search(r"versionName=([^\s]+)",adb("shell","dumpsys","package",PACKAGE))
    return m[1] if m else None


def run_android(old,new,current,version):
    server=fixture_server(new,version)
    try:
        adb("reverse",f"tcp:{PORT}",f"tcp:{PORT}")
        adb("install",str(old))
        assert installed_version()==current
        # テスト専用APKだけdebuggable。正式APKの署名やデータへは触れない。
        adb("shell",f"run-as {PACKAGE} mkdir -p files/settings files/charts")
        adb("shell",f"run-as {PACKAGE} sh -c 'cat > files/settings/range-ui-state.json'",
            input=json.dumps({"language":"ja","languageExplicit":True,"at5Prefix":"UpdateProbe"}).encode())
        adb("shell",f"run-as {PACKAGE} sh -c 'cat > files/charts/UpdateProbe_SOURCE_NOTICES.txt'",input=b"keep chart")
        adb("shell","appops","set",PACKAGE,"REQUEST_INSTALL_PACKAGES","allow")
        adb("shell","am","start","-n",PACKAGE+"/org.at5mapbuilder.mobile.MainActivity")
        notice=lambda value,node:("新版 v"+version in value or "New version v"+version in value)
        # 更新通知が現れてからキャプチャー。GPSボタンや言語欄と干渉していないことを確認。
        def notice_visible():
            tree=dump_ui()
            return tree is not None and any(notice((n.get("text","")+" "+n.get("content-desc","")).strip(),n) for n in tree.iter("node"))
        wait_until(notice_visible,90,"update notification visible")
        screenshot_android("android-update-notice.png")
        tap(notice,"update notification")
        screenshot_android("android-confirm-ja.png")
        tap(lambda v,n:v.lower() in ("cancel","キャンセル"),"cancel confirmation")
        assert installed_version()==current
        tap(notice,"update notification after cancellation")
        tap(lambda v,n:v.lower()=="ok","confirm update")
        # Android標準インストーラーにも明示的にOKを出す。adb install -rで代用しない。
        def installer_button(v,n):
            return v.lower() in ("update","install","更新","インストール") and n.get("package")!=PACKAGE
        def installer_visible():
            tree=dump_ui()
            return tree is not None and any(installer_button((n.get("text","")+" "+n.get("content-desc","")).strip(),n) for n in tree.iter("node"))
        wait_until(installer_visible,240,"Android system installer")
        screenshot_android("android-system-confirm.png")
        tap(installer_button,"Android system installer confirmation",timeout=30)
        wait_until(lambda:installed_version()==version,180,"installed APK version")
        assert adb("shell",f"run-as {PACKAGE} cat files/charts/UpdateProbe_SOURCE_NOTICES.txt")=="keep chart"
        saved=json.loads(adb("shell",f"run-as {PACKAGE} cat files/settings/range-ui-state.json"))
        assert saved.get("at5Prefix")=="UpdateProbe"
        # パッケージの置換が済んでも、標準インストーラーが閉じるまで少し時間がかかる。
        # ホーム画面を誤って成功キャプチャーにしないよう、新版UIを待つ。
        activity=PACKAGE+"/org.at5mapbuilder.mobile.MainActivity"
        time.sleep(8)
        adb("shell","am","start","-W","-n",activity)
        def updated_ui():
            tree=dump_ui()
            if tree is None:return False
            return any(n.get("package")==PACKAGE and
                       (n.get("text","")+" "+n.get("content-desc","")).strip() in ("v"+version, "v"+version+" v"+version)
                       for n in tree.iter("node"))
        try:
            wait_until(updated_ui,35,"updated application UI")
        except TimeoutError:
            adb("shell","am","start","-W","-n",activity)
            wait_until(updated_ui,90,"updated application UI after relaunch")
        screenshot_android("android-updated.png")
        print("Android: cancel, real APK download, signature check, OS confirmation, updated version, preserved data and relaunch OK")
    except BaseException:
        screenshot_android("android-failure.png")
        print(adb("logcat","-d","-t","300",check=False))
        raise
    finally:
        server.shutdown();server.server_close()
        adb("reverse","--remove",f"tcp:{PORT}",check=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("patch","windows","android"))
    parser.add_argument("args",nargs="+")
    a=parser.parse_args()
    if a.mode=="patch":
        patch_checkout(a.args[0]);return
    old,new,current,version=a.args
    (run_windows if a.mode=="windows" else run_android)(Path(old).resolve(),Path(new).resolve(),current,version)


if __name__=="__main__":
    main()
