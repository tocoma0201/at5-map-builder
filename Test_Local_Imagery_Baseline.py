"""Interactive baseline capture; requires the existing source installation."""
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
            raise SystemExit("Cancelled")
        return Path(value).resolve()
    imagery = choose("Select OneDrive_1_2026-12-24 imagery folder")
    save = choose("Select a separate empty folder for regression results")
    if any(save.iterdir()) or save == imagery or imagery in save.parents or save in imagery.parents or save == repo or repo in save.parents:
        raise SystemExit("Select an empty folder outside the imagery and repository")
    imc = choose("Select InsightMapCreator.exe", True)
    sb = choose("Select SeaBathy sat2at5.exe", True)
    bbox = simpledialog.askstring("Map area", "Enter south, west, north, east (decimal degrees), as in the previous successful build")
    if not bbox:
        raise SystemExit("Cancelled")
    values = [float(v) for v in bbox.replace(",", " ").split()]
    if len(values) != 4 or not (-85 < values[0] < values[2] < 85 and -180 <= values[1] < values[3] <= 180):
        raise SystemExit("Invalid map bounds")
    zoom = simpledialog.askinteger("Output zoom", "Use the same zoom as the previous build (15-17)", initialvalue=16, minvalue=15, maxvalue=17)
    if zoom is None or not messagebox.askyesno("Imagery rights", "Confirm permission to use this imagery for local testing?"):
        raise SystemExit("Cancelled")
    worktree = save / "baseline-source"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", str(worktree), BASELINE], check=True)
    subprocess.run([sys.executable, str(repo / "Test_Local_Imagery_Regression.py"), "before",
                    "--repo", str(worktree), "--imagery", str(imagery), "--save", str(save),
                    "--bbox", *map(str, values), "--zoom", str(zoom),
                    "--imc-exe", str(imc), "--seabathy-exe", str(sb),
                    "--confirm-imagery-rights"], check=True)
    messagebox.showinfo("Baseline", "Builds saved. Open the three AT5 outputs in Viewer.\n" + str(save / "before"))

if __name__ == "__main__":
    main()
