# Windows source installation

[日本語](WINDOWS_SOURCE.md) | [README (Windows installer)](README.en.md)

Follow these instructions only if you want to download the source ZIP or use Git and run the tool with your own Python installation. The Windows installer does not require these setup steps.

## Requirements

1. Windows 10 or 11.
2. Python 3.9 or later for Windows, available via `py`, `python` or `python3`.
3. Internet connection for retrieving map tiles and initially installing dependencies.
4. A microSD card if transferring maps to the fish finder.

## Setup

### 1. Extract the tool

Download the ZIP from the repository using **Code → Download ZIP** and extract it to any folder on your PC. A Git working tree can also be used. The folder location is up to you.

### 2. Install Python

If Python is not installed, double-click `Install_Python.bat`. On PCs with WinGet, it installs Python 3.14; otherwise it opens the official Python downloads page. Follow the on-screen instructions.

If Python is already installed, you do not need to reinstall it. Python from python.org, the Microsoft Store or WinGet is supported. The launcher detects available commands in the order `py -3`, `python`, `python3`. **The py command is not required.**

In PowerShell, run whichever of the following commands is available to verify Python 3.9 or later:

    python --version
    python3 --version
    py -3 --version

After installing Python, close and reopen any existing PowerShell or File Explorer windows.

### 3. Set up dependencies

Open PowerShell in the extracted tool folder and run:

    powershell -ExecutionPolicy Bypass -File .\setup.ps1

The script detects Python on Windows and runs `pip install --user -r requirements.txt` to install Pillow and other required libraries. Pillow is separate from Python itself, but you do not need to install it individually. The native conversion engine also uses Pillow. The script does not install IMC or SeaBathy.

**This completes the standard setup.** If you use local aerial imagery (GeoTIFF), follow the additional [local imagery setup](LOCAL_IMAGERY.en.md#setup).

## Launch the tool

Double-click `Start_AT5_Map_Builder.bat` in the extracted or cloned folder. The area selection interface opens in your browser. Continue from step 2 in the shared [map-building instructions](README.en.md#launch-and-build-a-map).

## Troubleshooting setup

If the native engine reports `Pillow DDS BC1 encoder unavailable; upgrade Pillow` in an existing Python environment, upgrade Pillow in the Python installation used by setup. See [AT5_NATIVE.md](./AT5_NATIVE.md) for the native engine's tested environment.

If installation is difficult, you can share the repository URL (https://github.com/tocoma0201/at5-map-builder) with an AI assistant for help. Before sharing screenshots or logs, check that they do not reveal usernames or personal folder names.
