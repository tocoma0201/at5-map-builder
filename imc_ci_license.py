"""承認済みの一回限りのCI試験で、確認済みIMC初回起動画面だけを操作する。"""
import argparse
import ctypes
from ctypes import wintypes
import io
import os
from pathlib import Path
import subprocess
import time
from PIL import Image, ImageGrab

# 2026-12-30の診断画像から取得した不可逆の比較用指紋。
# 配布物は別途SHA-256で固定し、画像サイズ・画面の3箇所・プロセスを照合する。
SIZE = (600, 400)
FINGERPRINTS = [
    ((10,28,586,359), "0100028100cda80104eca90988000263c558d25cd730a0d12fbc6b2aa9eb3548b5da95b4000000030017000100060001d481e991cd639a93952d50a491546a58a958ce409ceb5461d1254cb13a4ecb7298d253109bc257155ba00001001b2811d9ad6265ceb28da18643cdb19855cb11cb15c25c774dc2a549184001911c3981"),
    ((10,362,588,395), "92b20ca00d4ca341b4a258a04928a940301232a144414060800280018000c00000010000400100000003000102010100008300410b4103800b410ba00b410b200b410b900b410b900b410b000b410b200b410b900b410b90008100210101018040010000000100008000c0008000800000010000000000000000000000000000"),
    ((150,35,450,60), "004000000040000000400000004000000080000001000800330951003b2421403974ac4034a31800349352600924cd0039a61148b0925268a8b21068b8698b48b94d8d48b545dc48b729ae88366959c81e6b5948b6490b48b6c90ac834cb28400000080036548880356435001084994018c4180018c4100010c090000a409240"),
]


def dhash(img, box):
    crop = img.crop(box).convert("L").resize((33, 32), Image.Resampling.LANCZOS)
    bits = 0
    for y in range(32):
        for x in range(32):
            bits = (bits << 1) | (crop.getpixel((x,y)) > crop.getpixel((x+1,y)))
    return bits


def screenshot_distances(img):
    if img.size != SIZE:
        return None
    # 先の診断時に保存した画像と同じ圧縮条件に正規化。
    data = io.BytesIO()
    img.convert("RGB").save(data, format="JPEG", quality=70)
    data.seek(0)
    with Image.open(data) as encoded:
        return [min((dhash(candidate, box) ^ int(expected, 16)).bit_count()
                    for candidate in (img, encoded))
                for box, expected in FINGERPRINTS]


def recognized(img):
    distances = screenshot_distances(img)
    return distances is not None and all(d <= limit for d, limit in zip(distances, (36, 36, 80)))


def windows(pid, user32):
    result = []
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    @callback
    def capture(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        title = ctypes.create_unicode_buffer(256)
        kind = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, len(title))
        user32.GetClassNameW(hwnd, kind, len(kind))
        result.append((int(hwnd), title.value, kind.value))
        return True
    user32.EnumWindows(capture, 0)
    return result


def check_and_click(hwnd, pid, user32):
    """意図した画面の確認を再実施し、同じウィンドウ内のOKだけをクリック。"""
    img = ImageGrab.grab(window=hwnd)
    distances = screenshot_distances(img)
    if not recognized(img):
        raise RuntimeError(f"Unrecognized IMC window: size={img.size}, distances={distances}")
    user32.SetForegroundWindow(hwnd)
    time.sleep(.2)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("IMC is not foreground; refusing click")
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise RuntimeError("No window rectangle")
    if (rect.right-rect.left, rect.bottom-rect.top) != SIZE:
        raise RuntimeError(f"IMC window geometry differs: {rect.right-rect.left}x{rect.bottom-rect.top}")
    point = wintypes.POINT(150, 379)
    if not user32.ClientToScreen(hwnd, ctypes.byref(point)):
        raise RuntimeError("Cannot map IMC client coordinates")
    owner = wintypes.DWORD()
    target = user32.WindowFromPoint(point)
    user32.GetWindowThreadProcessId(target, ctypes.byref(owner))
    if owner.value != pid:
        raise RuntimeError("OK position is not inside the IMC process")
    if not recognized(ImageGrab.grab(window=hwnd)):
        raise RuntimeError("IMC window changed before click")
    user32.SetCursorPos(point.x, point.y)
    user32.mouse_event(2, 0, 0, 0, 0)
    user32.mouse_event(4, 0, 0, 0, 0)
    print(f"Confirmed initial IMC EULA screen; clicked the explicit OK button (distances={distances})", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--imc", type=Path, required=True)
    parser.add_argument("--authorized-once", action="store_true")
    args = parser.parse_args()
    if (not args.authorized_once or os.name != "nt" or
            os.environ.get("GITHUB_ACTIONS") != "true"):
        parser.error("Only a specifically authorized Windows CI run may use this helper")
    exe = args.imc.resolve()
    if exe.name.lower() != "insightmapcreator.exe" or not exe.is_file():
        parser.error("Expected official InsightMapCreator.exe")
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    proc = subprocess.Popen([str(exe)], cwd=exe.parent)
    clicked = False
    try:
        deadline = time.monotonic()+25
        while time.monotonic() < deadline and proc.poll() is None:
            for hwnd, title, kind in windows(proc.pid, user32):
                if title != "Insight Map Creator" or kind != "QWidget":
                    continue
                img = ImageGrab.grab(window=hwnd)
                distances = screenshot_distances(img)
                if recognized(img):
                    check_and_click(hwnd, proc.pid, user32)
                    clicked = True
                    break
                print(f"Waiting for known license screen: {img.size}, fingerprint distance={distances}", flush=True)
            if clicked:
                break
            time.sleep(1)
        if not clicked:
            raise RuntimeError("Known EULA screen did not appear; no input sent")
        # 画面の遷移を確認してから、通常の終了操作で設定を保存させる。
        deadline = time.monotonic()+25
        while time.monotonic() < deadline and proc.poll() is None:
            visible = windows(proc.pid, user32)
            still_eula = any(recognized(ImageGrab.grab(window=h)) for h, title, kind in visible
                             if title == "Insight Map Creator" and kind == "QWidget")
            if visible and not still_eula:
                print("EULA screen closed; subsequent window titles:", [(t,k) for _,t,k in visible], flush=True)
                for hwnd, _, _ in visible:
                    user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                proc.wait(timeout=15)
                return
            time.sleep(1)
        if proc.poll() is not None:
            print("IMC process exited after explicit OK", flush=True)
            return
        raise RuntimeError("EULA screen did not close")
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, timeout=15)


if __name__ == "__main__":
    main()
