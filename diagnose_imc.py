"""人工ラスタだけでIMCのKeyhole/Raster処理とAT5出力を診断する。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from unittest.mock import patch

from build_at5_map import validate_pgw
from build_map_raster import generate_images, plan_data
from configure_imc_keyhole_sap import configure_keyhole_sap
from configure_imc_raster_sap import configure_sap, find_raster_template
from at5_validator import validate
from at5_raster import levels_for
from test_provider_regression import fake_open

BBOX = (35.150, 139.150, 35.153, 139.153)
ZOOM = 16
LEVELS = (1, 8192)


def prepare(out):
    """通信をモックに差し替え、実地図は一切取得しない。"""
    plan = plan_data(BBOX, ZOOM, 8, "standard")
    with patch("map_raster_source.urllib.request.urlopen", side_effect=fake_open), \
         patch("map_raster_source.time.sleep"):
        generate_images(out, plan, refresh=True)
    plan = json.loads((out / "source-metadata.json").read_text(encoding="utf-8"))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted((out / "imc-input").glob("*.png"))}
    return plan, hashes


def process_windows(pid, report_dir, name):
    """停止時の対象プロセスのウィンドウ名を読む。入力や操作はしない。"""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    result = []
    visible_handles = []
    def title(hwnd):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, len(buf))
        return buf.value
    @callback
    def capture(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, buf, len(buf))
            visible = bool(user32.IsWindowVisible(hwnd))
            result.append({"title": title(hwnd), "class": buf.value, "visible": visible})
            if visible:
                visible_handles.append(int(hwnd))
        return True
    user32.EnumWindows(capture, 0)
    # CIの人工試験に限り、対象EXE自身が表示しているウィンドウだけを保存する。
    # ランナーのデスクトップ全体は撮らない。ウィンドウへの入力も行わない。
    if os.environ.get("GITHUB_ACTIONS") == "true":
        from PIL import ImageGrab
        for i, hwnd in enumerate(visible_handles[:3]):
            try:
                img = ImageGrab.grab(window=hwnd)
                img.thumbnail((1100, 850))
                target = report_dir / f"{name}-window-{i}.jpg"
                img.convert("RGB").save(target, quality=70)
                print("Captured target IMC window: " + target.name, flush=True)
            except Exception as exc:
                print(f"IMC window capture unavailable: {exc}", flush=True)
        # QtがUI Automationを公開していれば、ダイアログのテキストも取得できる。
        for hwnd in visible_handles[:3]:
            try:
                script = ("Add-Type -AssemblyName UIAutomationClient; "
                          "Add-Type -AssemblyName UIAutomationTypes; "
                          f"$e=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{hwnd}); "
                          "$e.FindAll([System.Windows.Automation.TreeScope]::Descendants,"
                          "[System.Windows.Automation.Condition]::TrueCondition) | Select-Object -First 80 | "
                          "ForEach-Object { $_.Current.ControlType.ProgrammaticName + ': ' + $_.Current.Name }")
                uia=subprocess.run(["powershell", "-NoProfile", "-Command", script],
                                   capture_output=True, text=True, errors="replace", timeout=10)
                print("IMC UI Automation: " + uia.stdout[:4000], flush=True)
            except Exception as exc:
                print(f"IMC UI Automation unavailable: {exc}", flush=True)
    return result[:30]


def run_imc(exe, sap, log, report_dir, name, timeout):
    """タイムアウト時もログとウィンドウ状態を残し、この試験のプロセスだけを停止する。"""
    report = {"stage": name, "status": "ERROR"}
    start = time.perf_counter()
    output = report_dir / (name + "-console.txt")
    print(f"START {name}: {sap.name} ({timeout}s timeout)", flush=True)
    with output.open("wb") as stream:
        proc = subprocess.Popen([str(exe), "-b", str(sap), str(log)],
                                cwd=exe.parent, stdout=stream, stderr=subprocess.STDOUT)
        try:
            report["exit_code"] = proc.wait(timeout=timeout)
            report["status"] = "EXITED" if report["exit_code"] == 0 else "FAILED"
        except subprocess.TimeoutExpired:
            report["status"] = "TIMEOUT"
            report["windows"] = process_windows(proc.pid, report_dir, name)
            # 子プロセスが残って次の比較に影響しないよう、対象PIDのツリーだけ終了。
            if os.name == "nt":
                cleanup = subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                         capture_output=True, text=True, errors="replace", timeout=15)
                report["taskkill_returncode"] = cleanup.returncode
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=15)
    report["elapsed_seconds"] = round(time.perf_counter()-start, 3)
    report["log_present"] = log.is_file()
    if log.is_file():
        raw = log.read_bytes()
        content = raw.decode("utf-8", errors="replace")
        report["process_complete"] = "Process Complete!" in content
        report["log_tail"] = content.splitlines()[-35:]
        (report_dir / (name + "-imc.log")).write_bytes(raw)
    else:
        report["process_complete"] = False
    if report["status"] == "EXITED":
        report["status"] = "PASS" if report["process_complete"] else "INCOMPLETE"
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return report


def raster_trial(exe, template, source, plan, root, reports, name, timeout):
    root.mkdir()
    work = root / "output"
    sap = root / "raster.sap"
    configure_sap(template, sap, work, None, source_folder=source,
                  min_resolution=LEVELS[0], max_resolution=LEVELS[1],
                  filter_alpha=0, filter_image_boundary=True,
                  atlas_description="M=IMCDiagnostic")
    result = run_imc(exe, sap, root / "raster.log", reports, name, timeout)
    files = sorted(work.rglob("*.at5")) if work.is_dir() else []
    result["at5_files"] = [{"name": p.name, "bytes": p.stat().st_size} for p in files]
    if files:
        try:
            result["validation"] = validate(files, "native", plan, source, *LEVELS)
            result["validation_status"] = "PASS"
        except Exception as exc:
            result["validation_status"] = "FAIL"
            result["validation_error"] = str(exc)
            # 全指定レベルの合否は変更せず、実際に存在する連続レベルだけの構造・画素も診断する。
            try:
                observed = sorted(int(k) for k in validate(files, "native")["levels"])
                result["observed_levels"] = observed
                if observed == list(levels_for(LEVELS[0], observed[-1])) and observed[-1] < LEVELS[1]:
                    result["observed_range_validation"] = validate(files, "native", plan, source,
                                                                     LEVELS[0], observed[-1])
                    result["observed_range_status"] = "PASS"
            except Exception as partial_exc:
                result["observed_range_status"] = "FAIL"
                result["observed_range_error"] = str(partial_exc)
    else:
        result["validation_status"] = "NOT_RUN"
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--imc", type=Path)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--reports", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=75)
    p.add_argument("--prepare-only", action="store_true")
    a = p.parse_args(argv)
    if not 10 <= a.timeout <= 240:
        p.error("timeout must be 10–240 seconds")
    if not a.prepare_only and (os.name != "nt" or not a.imc or not a.imc.is_file()):
        p.error("Windows and --imc executable are required")
    root, reports = a.work.resolve(), a.reports.resolve()
    root.mkdir(parents=True, exist_ok=False)
    reports.mkdir(parents=True, exist_ok=False)
    plan, hashes = prepare(root / "shared")
    result = {"synthetic": True, "device_compatibility": "NOT_TESTED",
              "png_sha256": hashes, "stages": {}}
    if a.prepare_only:
        print(json.dumps(result, indent=2))
        return 0
    exe = a.imc.resolve()
    source = root / "shared" / "imc-input"
    try:
        template = find_raster_template(exe)
        result["template_sha256"] = hashlib.sha256(template.read_bytes()).hexdigest()
        # 1. 従来のKeyhole処理を単独で試す。
        keyroot = root / "keyhole"
        keysource = keyroot / "input"
        shutil.copytree(source, keysource)
        pgws = sorted(keysource.glob("*.pgw"))
        baseline = {p.name: p.read_bytes() for p in pgws}
        for path in pgws:
            path.unlink()
        keysap = keyroot / "keyhole.sap"
        configure_keyhole_sap(template, keysource / "map_overlays.kml", keysap)
        key = run_imc(exe, keysap, keyroot / "keyhole.log", reports, "keyhole", a.timeout)
        result["stages"]["keyhole"] = key
        generated = sorted(keysource.glob("*.pgw"))
        key["pgw_expected"] = len(pgws)
        key["pgw_generated"] = len(generated)
        if key["status"] == "PASS":
            try:
                if {f.name for f in generated} != set(baseline):
                    raise ValueError("Keyhole output PGW missing or unexpected")
                for f in generated:
                    validate_pgw(f)
                key["pgw_validation"] = "PASS"
                key["pgw_byte_equal_to_builtin"] = all(f.read_bytes() == baseline[f.name] for f in generated)
                if generated:
                    f = generated[0]
                    key["pgw_sample"] = {"generated": f.read_text(encoding="ascii", errors="replace"),
                                         "builtin": baseline[f.name].decode("ascii", errors="replace")}
                print("Keyhole PGW:", json.dumps({k:v for k,v in key.items() if k.startswith("pgw_")}), flush=True)
            except Exception as exc:
                key["pgw_validation"] = "FAIL"
                key["error"] = str(exc)
            if key.get("pgw_validation") == "PASS":
                result["stages"]["raster_after_keyhole"] = raster_trial(
                    exe, template, keysource, plan, root/"raster-after-keyhole",
                    reports, "raster-after-keyhole", a.timeout)
        # 2. Keyholeの成否と独立に、既存Python生成PGWを使うRaster処理を試す。
        result["stages"]["raster_direct"] = raster_trial(
            exe, template, source, plan, root/"raster-direct",
            reports, "raster-direct", a.timeout)
    except Exception as exc:
        result["diagnostic_error"] = f"{type(exc).__name__}: {exc}"
        print(result["diagnostic_error"], flush=True)
    finally:
        (reports / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",
                                            encoding="utf-8")
    # 実機互換性は含まない。通常経路でAT5検証できた場合だけ成功とする。
    normal = result["stages"].get("raster_after_keyhole", {})
    return int(normal.get("status") != "PASS" or normal.get("validation_status") != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
