"""基準データ保存ツール（ソース版のセットアップが必要です）。"""
import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
from Test_Local_Imagery_Regression import BASELINE

def main():
    root = tk.Tk()
    root.withdraw()
    repo = Path(__file__).resolve().parent
    def choose(title, file=False):
        value = (filedialog.askopenfilename(title=title, filetypes=[("EXE", "*.exe")])
                 if file else filedialog.askdirectory(title=title))
        if not value:
            raise SystemExit("キャンセルしました。")
        return Path(value).resolve()
    imagery = choose("2015年のGeoTIFFが入ったフォルダーを選択")
    save = choose("回帰テスト結果の保存先（空のフォルダー）を選択")
    if any(save.iterdir()) or save == imagery or imagery in save.parents or save in imagery.parents or save == repo or repo in save.parents:
        raise SystemExit("航空写真とリポジトリの外にある空のフォルダーを指定してください。")
    bbox = simpledialog.askstring("地図作成範囲", "南・西・北・東の座標を10進数で入力してください（カンマ区切り）")
    if not bbox:
        raise SystemExit("キャンセルしました。")
    values = [float(v) for v in bbox.replace(",", " ").split()]
    if len(values) != 4 or not (-85 < values[0] < values[2] < 85 and -180 <= values[1] < values[3] <= 180):
        raise SystemExit("地図作成範囲が正しくありません。")
    zoom = simpledialog.askinteger("出力ズームレベル", "出力ズームレベルを指定してください（15～17）", initialvalue=16, minvalue=15, maxvalue=17)
    if zoom is None or not messagebox.askyesno("航空写真の利用許可", "この航空写真をローカルでの検証に利用する許可がありますか？"):
        raise SystemExit("キャンセルしました。")
    worktree = save / "baseline-source"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", str(worktree), BASELINE], check=True)
    subprocess.run([sys.executable, str(repo / "Test_Local_Imagery_Regression.py"), "before",
                    "--repo", str(worktree), "--imagery", str(imagery), "--save", str(save),
                    "--bbox", *map(str, values), "--zoom", str(zoom),
                    "--confirm-imagery-rights"], check=True)
    messagebox.showinfo("基準データ保存完了", "地図を保存しました。AT5 Map Viewerで表示を確認してください。\n" + str(save / "before"))

if __name__ == "__main__":
    main()
