# Windows installer

[日本語](WINDOWS_PACKAGE.md) | [README](README.en.md) | [Android](MOBILE_APP.en.md)

Test installer for 64-bit Windows 10/11. The existing source ZIP/Git/Python installation remains available.

1. When an official installer is attached to a [GitHub release](https://github.com/tocoma0201/at5-map-builder/releases), download it from that release’s Assets. For the current evaluation build, download and extract `Windows-x64-Installer-<run_id>` from a successful test-branch [package workflow](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) before the artifact expires.
2. Run `AT5MapBuilder-<version>-Windows-x64-Setup.exe`. This test installer is not code-signed. Run it only if you trust the repository and have verified the build.
3. Install in the per-user folder (default: %LOCALAPPDATA%\Programs\AT5MapBuilder). Python, Tcl/Tk, Pillow, and GeoTIFF dependencies are bundled. No separate Python or setup.ps1 is required.
4. Start AT5 Map Builder from the Start menu; the existing browser, PowerShell and Viewer workflow is retained.
5. IMC and SeaBathy are not bundled. Configure them separately only if needed.

The installed copy does not change the Git working tree or system Python. Existing user settings in %LOCALAPPDATA%\AT5MapBuilder are shared. Work data is generated in the install folder; save important generated charts separately before upgrading or uninstalling. Uninstall via Windows Settings. The installer does not deliberately delete generated charts.
