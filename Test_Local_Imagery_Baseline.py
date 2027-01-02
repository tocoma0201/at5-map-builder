"""基準データ保存ツール。"""
import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from Test_Local_Imagery_Regression import BASELINE

def select_bounds(imagery):
    import rasterio
    from rasterio.warp import transform
    from rasterio.windows import Window
    for path in sorted(imagery.rglob("*")):
        if path.suffix.lower() not in (".tif", ".tiff"):
            continue
        with rasterio.open(path, GEOREF_SOURCES="INTERNAL") as ds:
            if not ds.crs or ds.count not in (3, 4):
                continue
            for fy in (.5, .25, .75, .1, .9):
                for fx in (.5, .25, .75, .1, .9):
                    col, row = int(ds.width * fx), int(ds.height * fy)
                    if not ds.dataset_mask(window=Window(col, row, 1, 1)).any():
                        continue
                    x, y = ds.xy(row, col)
                    lon, lat = transform(ds.crs, "EPSG:4326", [x], [y])
                    lon, lat = lon[0], lat[0]
                    if not (-84 < lat < 84 and -179.99 < lon < 179.99):
                        continue
                    # 有効画素を中心とする小範囲。ZL16の数タイル程度。
                    return [lat-.002, lon-.002, lat+.002, lon+.002]
    raise RuntimeError("有効なカラー航空写真の画素を自動選択できませんでした。")

def main():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    repo = Path(__file__).resolve().parent
    def choose(title, initial):
        value = filedialog.askdirectory(parent=root, title=title, initialdir=str(initial))
        if not value:
            raise SystemExit("キャンセルしました。")
        return Path(value).resolve()
    imagery = choose("2015年のGeoTIFFが入ったフォルダーを選択", repo.parent)
    base = choose("回帰テスト結果の保存先を選択", repo.parent)
    if base == imagery or imagery in base.parents or base in imagery.parents or base == repo or repo in base.parents or base in repo.parents:
        raise RuntimeError("航空写真とリポジトリの外にある専用フォルダーを指定してください。")
    if not messagebox.askyesno("航空写真の利用許可", "この航空写真をローカルでの検証に利用する許可がありますか？", parent=root):
        raise SystemExit("キャンセルしました。")
    print("航空写真から地図作成範囲を自動選択しています。", flush=True)
    values = select_bounds(imagery)
    save = base
    if any(base.iterdir()):
        i = 1
        while (base / f"retry-{i}").exists():
            i += 1
        save = base / f"retry-{i}"
        save.mkdir()
    print("地図作成範囲：", values, "出力ズーム：16", flush=True)
    print("保存先：", save, flush=True)
    worktree = save / "baseline-source"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", str(worktree), BASELINE], check=True)
    print("内製Pythonで基準地図を作成しています。", flush=True)
    subprocess.run([sys.executable, str(repo / "Test_Local_Imagery_Regression.py"), "before",
                    "--repo", str(worktree), "--imagery", str(imagery), "--save", str(save),
                    "--bbox", *map(str, values), "--zoom", "16",
                    "--confirm-imagery-rights"], check=True)
    messagebox.showinfo("基準データ保存完了", "地図を保存しました。AT5 Map Viewerで表示を確認してください。\n" + str(save / "before"), parent=root)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("エラー：基準データの保存に失敗しました。", flush=True)
        print(exc, flush=True)
        sys.exit(1)
