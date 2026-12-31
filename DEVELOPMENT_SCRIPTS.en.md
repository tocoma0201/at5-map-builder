# Developer scripts and GitHub Actions

[日本語](DEVELOPMENT_SCRIPTS.md) | [Development and release process](RELEASE_PROCESS.en.md)

This guide is for developers maintaining the application, tests and packages. It centralizes script purposes and execution order. Run commands from the repository root unless otherwise stated.

## 1. Build distribution packages

Windows and Android reuse the common Python source and root VERSION file. Rebuild the packages from the commit to distribute; changing the repository does not update packages already distributed.

Run [Windows installer and Android APK](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) via GitHub Actions and choose the target branch. On the current test branch, changes to `packaging/**` or that workflow also trigger it. Ordinary Python-only changes do not automatically build packages. Successful runs provide Artifacts; publishing a GitHub Release is a separate, currently manual step.

| File | Role |
|---|---|
| `.github/workflows/app-packages.yml` | Build, test and upload Windows and Android packages |
| `packaging/windows/stage.py` | Stage standalone Python, dependencies and application |
| `packaging/windows/Launch_AT5.bat` | Start the installed application with bundled Python |
| `packaging/windows/installer.iss` | Inno Setup installer/uninstaller definitions |
| `packaging/android/prepare.py` | Stage shared Python and Leaflet |
| `packaging/android/stage_geo_native.py` | Stage Android native libraries, projection data and license documents |
| `packaging/android/build.gradle`, `settings.gradle`, `app/build.gradle` | Gradle, Chaquopy, SDK, dependencies, ABIs and version |
| `packaging/android/android_runtime.py` | Android HTTP server, background build, storage, Viewer and ZIP export |
| `packaging/android/mobile_bc1.py` | Android BC1 encoder |
| `packaging/android/app/src/main/java/org/at5mapbuilder/mobile/MainActivity.java` | WebView, system file/folder dialogs and export |

### Windows x64 local build

Use official CPython 3.12 x64 with Tcl/Tk, Inno Setup 6 and network access to obtain dependencies.

```powershell
python packaging/windows/stage.py
$version = (Get-Content VERSION -Raw).Trim()
Push-Location packaging/windows
try {
    & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$version" installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Installer compilation failed" }
} finally { Pop-Location }
```

Staging: `packaging/windows/stage/`; installer: `packaging/windows/dist/`. CI checks isolated installation, Python and application imports, and uninstall. Verify GUI launch, map creation and Viewer on Windows before formal distribution. The current installer is unsigned.

### Android local build (Linux or CI)

Use Python 3.12, Java 17, Gradle 8.9, Android SDK 35, npm and network access. Keep this order: prepare.py removes the previous staged bundle.

```bash
tmp=$(mktemp -d)
mkdir -p "$tmp/leaflet"
npm pack leaflet@1.9.4 --pack-destination "$tmp"
tar -xzf "$tmp/leaflet-1.9.4.tgz" -C "$tmp/leaflet"
cp "$tmp/leaflet/package/LICENSE" "$tmp/leaflet/package/dist/LICENSE"
python packaging/android/prepare.py "$tmp/leaflet/package/dist"
python -m pip install zstandard==0.25.0
python packaging/android/stage_geo_native.py
(cd packaging/android && AT5_BUILD_PYTHON=python gradle --no-daemon :app:assembleDebug)
```

APK: `packaging/android/app/build/outputs/apk/debug/`. The bundle and shared libraries are generated under `packaging/android/app/src/main/python/at5_bundle/` and `app/src/main/jniLibs/<ABI>/` under the Android project; keep generated files out of Git.

The APK uses prebuilt Flet wheels (NumPy 2.4.6, Rasterio 1.5.2 and GDAL 3.13.3) and Android shared libraries. Architecture-independent PROJ 9.9.0 and GDAL 3.13.3 data come from pinned, SHA-256-verified conda-forge packages; no Linux executables are included. License documents supplied by these wheels and data packages are retained in the APK. Review the full dependency license set before formal distribution. [Flet wheel index](https://pypi.flet.dev/).

Supported ABIs: arm64-v8a and x86_64. The test APK uses application ID `org.at5mapbuilder.mobile.test`; release signing is not configured. APKs signed with different keys cannot update each other; export important maps before uninstalling. Android does not bundle IMC or SeaBathy. Android-only adaptations reside in its runtime to preserve desktop behavior.

## 2. Automated tests and diagnostics

| Workflow (.github/workflows/) | Purpose |
|---|---|
| `regression.yml` | Shared Python and JavaScript regression tests |
| `app-packages.yml` | Build and check Windows installer and Android APK |
| `android-apk-smoke.yml` | Start existing APK and check menu; manual run takes successful package workflow run ID |
| `android-geotiff-test.yml` | Isolated probe APK tests synthetic GeoTIFF reprojection, preview, AT5, Viewer, ZIP; probe excluded from distribution |
| `device-map-pairs.yml` | Three-engine comparison on identical data, subject to data rights |
| `imc-diagnostic.yml` | Windows IMC synthetic diagnostic |
| `seabathy-smoke.yml` | Windows SeaBathy conversion test |
| `release-check.yml` | Pre-release AT5 and UI checks with synthetic or approved online maps |
| `version-tag.yml` | Git tag from VERSION on main |

Offline regression tests (Python 3.12, Node.js):

```bash
python -m pip install -r requirements.txt -r requirements-local-imagery.txt
python -m unittest discover -v
node test_provider_ui.js
node test_provider_ui.js --test
node --test test_at5_viewer.js
```

Record the tested commit, dependency versions and Actions run ID. See each workflow for its precise dependency versions and triggers. Download online maps or upload chart artifacts only with verified rights. CI success alone does not establish device compatibility.

| Script | Purpose |
|---|---|
| `test_*.py`, `test_*.js` | Shared functions, providers, UI, engines, output, overwrite and mobile regression tests |
| `test_android_package.py` | Android runtime adapter tests on host Python |
| `test_android_geotiff_probe.py` | Synthetic GeoTIFF import through export inside the probe APK |
| `android-emulator-smoke.sh` | ADB startup/UI checks, logs and screenshots |
| `check_mobile_layout.py` | Phone, tablet and desktop layout checks |
| `capture_release_ui.py` | UI captures for release review |
| `release_test.py` | Map generation, baseline comparisons, release tests |
| `build_device_pairs.py` | Matching charts for three-engine device comparison |
| `benchmark_at5_native.py` | Native-engine performance benchmark |
| `diagnose_imc.py`, `inspect_imc_output.py` | IMC diagnostics and output inspection |
| `imc_ci_license.py` | IMC license-confirmation handling for CI |

## 3. Shared application and conversion code

| File | Purpose |
|---|---|
| `setup.ps1`, `Install_Python.bat`, `Start_AT5_Map_Builder.bat` | Source-based setup and launch |
| `Test_AT5_Map_Builder.bat` | Device-test mode launcher |
| `at5_map_builder_ui.py` | Browser UI, state and build initiation |
| `build_at5_map.py`, `build_map_raster.py` | Build orchestration and source raster generation |
| `map_providers/`, `map_raster_source.py` | Provider definitions and map coordinate/image handling |
| `local_imagery.py`, `requirements-local-imagery.txt` | Local GeoTIFF, reprojection and optional dependencies |
| `manitoba_contours.py` | Manitoba lake contours |
| `at5_native.py`, `at5_raster.py`, `at5_writer.py` | Native stage, raster and AT5 writing |
| `at5_decoder.py`, `at5_validator.py`, `at5_integrity.py` | AT5 decoding, validation and integrity |
| `at5_output.py` | Output names and existing-file management |
| `at5_map_viewer.py` | AT5 inspection Viewer |
| `seabathy_backend.py` | SeaBathy adapter |
| `configure_imc_raster_sap.py`, `configure_imc_keyhole_sap.py`, `create_raster_filter_boundary.py` | IMC settings and extent control |
| `version_check.py`, `VERSION` | Update notifications and version |

Update this index and associated Actions whenever scripts are added, removed or moved.

## 4. Related developer documentation

- [Development and release process](RELEASE_PROCESS.en.md) — branches, versions, tags
- [Pre-release checks](RELEASE_CHECK.md) — baseline, cache and reports
- [Native engine](AT5_NATIVE.md) / [AT5 validation](AT5_VALIDATION.md)
- [Three-engine acceptance](AT5_ENGINE_ACCEPTANCE.en.md) / [Comparison results](AT5_ENGINE_COMPARISON_RESULT.md)
- [AT5 license review](AT5_LICENSE_REVIEW.md) / [Device-test data rights](AT5_DEVICE_TEST_RIGHTS.md)
- [SeaBathy tests](SEABATHY_TEST.en.md) / [Mobile layout checks](MOBILE_LAYOUT.md)
