# Developer scripts and GitHub Actions

[日本語](DEVELOPMENT_SCRIPTS.md) | [Development and release process](RELEASE_PROCESS.en.md)

This developer index identifies the purpose of repository scripts and modules. Scripts and workflow definitions are the source of truth for commands, dependency versions and execution order; this index does not duplicate them.

## 1. Packaging

Packages are built through the [Windows installer and Android APK](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) workflow (automatically for release tags, manually for development). See its definition for execution details.

| File | Role |
|---|---|
| `packaging/windows/stage.py` | Stage standalone Python, dependencies and application |
| `packaging/windows/Launch_AT5.bat` | Start the installed application with bundled Python |
| `packaging/windows/installer.iss` | Inno Setup installer/uninstaller definitions |
| `packaging/android/prepare.py` | Stage shared Python and Leaflet |
| `packaging/android/stage_geo_native.py` | Stage Flet Android shared libraries, PROJ/GDAL data and license documents (pins and hashes in script) |
| `packaging/android/build.gradle`, `settings.gradle`, `app/build.gradle` | Gradle, Chaquopy, SDK, dependencies, ABIs and version |
| `packaging/android/android_runtime.py` | Android HTTP server, background build, storage, Viewer and ZIP export |
| `packaging/android/mobile_bc1.py` | Android BC1 encoder |
| `packaging/android/app/src/main/java/org/at5mapbuilder/mobile/MainActivity.java` | WebView, system file/folder dialogs and export |

## 2. Automated tests and diagnostics

These workflows call test and diagnostic scripts. See each YAML definition for commands and triggers.

| Workflow (.github/workflows/) | Purpose |
|---|---|
| `regression.yml` | Shared Python and JavaScript regression tests |
| `app-packages.yml` | Build and check Windows installer and Android APK |
| `package-update-test.yml` | Build two temporary packages and test installation updates and data retention |
| `android-apk-smoke.yml` | Check APK startup and menu, including initial device locale; run automatically after test-branch packaging or manually with a package run ID |
| `android-geotiff-test.yml` | Isolated probe APK tests synthetic GeoTIFF reprojection, preview, AT5, Viewer, ZIP; probe excluded from distribution |
| `device-map-pairs.yml` | Three-engine comparison on identical data, subject to data rights |
| `imc-diagnostic.yml` | Windows IMC synthetic diagnostic |
| `seabathy-smoke.yml` | Windows SeaBathy conversion test |
| `release-check.yml` | Pre-release AT5 and UI checks with synthetic or approved online maps |
| `version-tag.yml` | Check signing configuration; create Git tag from VERSION on main; build and publish both verified stable packages |

| Script | Purpose |
|---|---|
| `test_android_package.py` | Android runtime adapter and GPS selection UI tests on host Python/Node.js |
| `test_android_geotiff_probe.py` | Synthetic GeoTIFF import through export inside the probe APK |
| `android-emulator-smoke.sh` | ADB startup/UI checks, simulated GPS fixes, logs and screenshots |
| `check_mobile_layout.py` | Phone, tablet and desktop layout checks |
| `capture_release_ui.py` | UI captures for release review |
| `release_test.py` | Map generation, baseline comparisons, release tests |
| `build_device_pairs.py` | Matching charts for three-engine device comparison |
| `benchmark_at5_native.py` | Native-engine performance benchmark |
| `diagnose_imc.py`, `inspect_imc_output.py` | IMC diagnostics and output inspection |
| `imc_ci_license.py` | IMC license-confirmation handling for CI |

### Individual regression tests

| File | Coverage |
|---|---|
| `test_at5_native.py`, `test_at5_validation.py` | Native AT5 generation, structure and image validation |
| `test_build_completion.py` | Viewer on success and existing chart protection |
| `test_canada_imagery.py`, `test_cbmt.py` | Canadian imagery, bathymetry and CBMT |
| `test_device_mode.py`, `test_device_pairs.py` | Device-test mode and three-engine comparison |
| `test_imc_ui_errors.py`, `test_seabathy_backend.py` | IMC error messages and SeaBathy adapter |
| `test_local_imagery.py` | GeoTIFF position, color, missing data and AT5 |
| `test_mobile_build.py` | Background build from phone layout |
| `test_provider_registry.py`, `test_provider_regression.py` | Provider registry, restrictions, imagery and attribution |
| `test_provider_ui.js` | Provider UI switching and device-test mode |
| `test_at5_viewer.js` | Viewer resolutions, position, scale and touch |
| `test_release_test.py` | Release verification logic |
| `test_requirements_encoding.py` | pip encoding compatibility on non-UTF-8 locales |
| `test_tile_fallback.py` | Missing tiles |
| `test_version_check.py` | Update notifications and network failure handling |
| `test_package_update.py` | Local release fixture and Windows/Android upgrade validation in disposable Actions runners |

## 3. Shared application and conversion code

| File | Purpose |
|---|---|
| `Install_Python.bat` | Install Python for the source version |
| `setup.ps1`, `requirements.txt` | Source version dependency setup |
| `Start_AT5_Map_Builder.bat` | Launch the source version |
| `Test_AT5_Map_Builder.bat` | Device-test mode launcher |
| `at5_map_builder_ui.py` | Browser UI, state and build initiation |
| `build_at5_map.py`, `build_map_raster.py` | Build orchestration and source raster generation |
| `map_providers/` | Region-specific providers (gsi, usgs, canada, nrcan, manitoba, australia, argentina, uruguay, eox) |
| `map_raster_source.py` | Map coordinate and image handling |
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
