"""保存済みの基準データを使う回帰テスト。"""
import json
import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

def main():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    repo = Path(__file__).resolve().parent
    selected = filedialog.askdirectory(parent=root, title="基準データの保存先（retry-1）を選択", initialdir=str(repo.parent / "AT5-Regression"))
    if not selected:
        return
    save = Path(selected)
    before = save / "before"
    config = json.loads((before / "snapshot.json").read_text(encoding="utf-8"))["config"]
    cmd = json.loads((before / "native" / "command.json").read_text(encoding="utf-8"))
    imagery = Path(cmd[cmd.index("--local-imagery") + 1])
    print("保存済みの設定で修正後の地図を作成・比較します。", flush=True)
    subprocess.run([sys.executable, str(repo / "Test_Local_Imagery_Regression.py"), "after",
                    "--repo", str(repo), "--imagery", str(imagery), "--save", str(save),
                    "--bbox", *map(str, config["bbox"]), "--zoom", str(config["zoom"]),
                    "--confirm-imagery-rights"], check=True)
    messagebox.showinfo("回帰テスト合格", "中間画像の全画素と座標が一致しました。\nAT5 Map Viewerで表示を確認してください。\n" + str(save / "after" / "native" / "AT5"), parent=root)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("回帰テストに失敗しました：", exc, flush=True)
        sys.exit(1)
