# Development and release process

## Developer documentation

- [Scripts and Actions index](DEVELOPMENT_SCRIPTS.en.md) — shared code, packaging, tests and diagnostics
- [Pre-release checks](RELEASE_CHECK.md)
- [日本語の開発・リリース手順](RELEASE_PROCESS.md)

## Versions and tags

The version number is managed in the root `VERSION` file. Use a value such as `0.1.0`, without the leading `v`.

When a commit that changes `VERSION` is pushed to `main`, GitHub Actions validates the value and automatically creates a Git tag such as `v0.1.0` pointing to that commit. Normal version updates do not require manually creating a tag.

To tag the current commit without changing `VERSION` (for example, for an initial publication), open the Actions tab, select the workflow labeled 「VERSIONからリリースタグを作成」 (Create release tag from VERSION), choose the `main` branch and run it manually. The tag points to the current commit on `main`.

Automatic execution occurs only when a push to `main` changes the root `VERSION` file. Changes only to source files, README files or workflow definitions do not trigger it. Manual execution creates a tag only when `main` is selected.

The workflow uses the `GITHUB_TOKEN` with `contents: write` permission limited to that job. It does not use a personal access token or additional credentials, and does not change repository-wide permissions.

### Duplicate tags

If the same tag already points to the same commit, rerunning succeeds. If the tag points to a different commit, the workflow fails without overwriting it. Change `VERSION` to a new, unused version.

After creating a new stable version tag (for example `v0.7.0`), the workflow builds the Windows installer and Android APK from the same commit. A separately pushed stable version tag also triggers packaging. Ordinary commits, rechecking published tags, and prerelease tags do not automatically build packages. If publication failed after tag creation, rerun the release workflow on the same main commit.

For development or rebuilding, manually run [Windows installer and Android APK](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml). Retrieve the generated artifacts in Actions. A stable tag builds a signed release APK; development branches build debug APKs. A manual development run does not publish to Releases.

A stable VERSION update on `main` automatically publishes both packages to [GitHub Releases](https://github.com/tocoma0201/at5-map-builder/releases) only after both builds and checks succeed. The Android release APK requires the permanent signing key. Its configuration is checked on VERSION-changing PRs into develop and before stable tag creation. A separately pushed tag or manual development package run only generates artifacts. After publication verify that Assets contains `AT5MapBuilder-<version>-Windows-x64-Setup.exe` and `AT5MapBuilder-Android-v<version>.apk`.

### Android release signing (one-time setup)

Generate and securely back up a dedicated signing key with the JDK keytool. Register its Base64-encoded keystore as `ANDROID_KEYSTORE_BASE64`, the store password as `ANDROID_KEYSTORE_PASSWORD`, alias as `ANDROID_KEY_ALIAS` and key password as `ANDROID_KEY_PASSWORD` in repository Settings → Secrets and variables → Actions. Never commit the key or passwords. All official versions must use the same signing key to preserve installed users' ability to upgrade.

### Update verification before release

Run the 「パッケージの更新テスト」 Actions workflow manually on develop or another development branch. It builds two consecutive versions in a disposable checkout with a local release fixture, downloads and installs the upgrade, and verifies data and settings retention on Windows and Android. Android uses an ephemeral test key and an emulator to exercise cancellation and the system installer. No official VERSION, tags, Releases or production signing keys are changed. Test packages are not published.

## Branch workflow

- `main`: released, stable version.
- `develop`: next fixes and development work.

The `develop` branch was created from `main`. Make routine changes on `develop` and open a pull request from `develop` to `main` when the release is ready. Merge after review and testing. When a repository is public, all branches, including `develop`, and their commit histories are publicly visible.

For the initial publication, the planned version was `0.1.1`: finalize the release contents on `develop`, merge the `VERSION` change into `main`, verify that Actions creates the `v0.1.1` tag, and then the repository owner changes visibility to public. This describes the initial publication plan, not a version to reuse for subsequent releases.

To create a tag without changing `VERSION`, manually run the release-tag workflow from the Actions tab with `main` selected.

## Where to check

Check the workflow result in the repository's Actions tab and the created tags under Tags. If a tag is missing, investigate the workflow result, the format of `VERSION`, and whether a tag with that name already exists.

## Required checks before publication for US users

Do not publish the US map support until all of the following have been checked:

- Confirm that both USGS aerial imagery and USGS topographic maps can be built from area selection through tile retrieval to AT5 generation.
- Display both generated maps on a real device or the target software and check for failures, blank areas, and tiles from the wrong geographic region.
- Verify source terms for officially supported services and separately identify experimental services, enforce known exclusions, and verify rights for any map imagery actually published with the software. Do not distribute generated AT5 files or tile caches with the software.
- Confirm that attribution, build parameters and usage notices can be kept alongside the AT5 files and are documented in the README and English user guidance.
- Recheck the official links in [Map data, rights, and safety notice](./DATA_AND_SAFETY.en.md) immediately before publication, and record the verification date and any changes.
- Explain in Japanese and English that map accuracy and navigation safety are not guaranteed, and that users must verify attribution, applicable regional laws and the display on their own device.

These are publication-readiness checks. Disclaimers and attribution are not substitutes for required permissions or procedures and do not eliminate all legal liability. If terms remain unclear, exclude the affected area from publication or obtain professional advice before publishing.

[日本語版の開発・リリース手順](./RELEASE_PROCESS.md)

## Pre-publication review record for US support (2026-12-10)

- [x] Built Florida Keys USGS Topo and aerial imagery at ZL16 and displayed both on Elite Ti2 (browser and device photographs in README.en.md). Gray preview area lies outside the selected bounds. Photographs do not establish completeness of every tile or compatibility across all regions.
- [x] Rechecked official [terms](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map), [credit guidance](https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs), [base map descriptions](https://www.usgs.gov/faqs/what-are-base-map-services-or-urls-used-national-map), [Topo](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer) and [Imagery Only](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer). Topo describes its source data as public domain; the provider list matches the code apart from the service refresh-date suffix. Imagery attribution also matches. Added USGS's requested general acknowledgment and official terms links to the source notice.
- [ ] Continental US imagery is primarily NAIP ([USDA material](https://www.fsa.usda.gov/Internet/FSA_Notice/ap_26.pdf) describes public-domain availability); Natural Earth is [public domain](https://www.naturalearthdata.com/about/terms-of-use/). Rights for individual partner imagery and Alaska SPOT restrictions remain unresolved. The official service explicitly limits direct download of Alaska imagery. Rights for every US region and tile have not been cleared; area-specific review is required.
- [x] Executed the source-notice generation function with test metadata for Topo and imagery; verified filenames, credits, official URLs, bounds, zoom, timestamp and safety text. Both READMEs and safety documents cover these notices.
- [x] On 2026-12-10, inspected the actual Windows build notices supplied by the owner: `TestUSGS16_SOURCE_NOTICES.txt` (01:19:45 UTC) and `TestUSGS16IMG_SOURCE_NOTICES.txt` (01:22:14 UTC). Both contain bounds [24.88, -80.73, 24.97, -80.6], ZL16, service credits, requested USGS acknowledgment, official links and bilingual rights, safety and liability notices. Imagery also includes the source-specific restrictions link. A subsequent Explorer screenshot verified co-location.
- [x] Rechecked on 2026-12-10: replaced the unreadable USGS imagery-source FAQ with the verified Imagery Only service information and the GSI usage-notes link with the verified [GSI content terms](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html). Updated both languages' safety documents and README links.
- [x] Confirmed Japanese and English safety, liability and user-verification guidance.

- [x] Code review: build_at5_map.py copies AT5 files to destination, then passes the same destination to write_source_notice. Co-location logic is verified; the supplied Explorer screenshot confirms both sets in F:\ShadedRelief, each with 14 AT5 resolution files (1–8192) and its corresponding notice.

Publication status: Topo source-level review complete; imagery remains experimental. USGS Topo is officially supported. USGS Imagery Only remains experimental: builds are limited to the rectangle 24–50° N, 125–66° W, including any margin. This rectangle is not an exact national border or NAIP coverage boundary. Alaska and other areas outside it are excluded from builds. Before downloading or converting imagery, verify rights for the selected area, including fallback imagery. The UI requests confirmation at build time; for CLI builds, specify `--confirm-imagery-rights` only after verification. Use Topo if rights cannot be verified. Confirmation is not proof of permission.

- [x] Added geographic and explicit rights-confirmation restrictions to the build scripts; locally checked Florida Keys acceptance, Alaska rejection, unaffected Topo planning, and missing-confirmation rejection.
- [ ] Confirm the exact provenance and publication rights of the Florida Keys aerial screenshots (including preview imagery outside the selected rectangle); replace or omit them if not verified.  No blanket clearance is claimed.

- Windows regression report (2026-12-10): Alaska imagery refusal confirmed; USGS Topo and GSI standard map builds succeeded after the UI connectivity fixes. Repeated invalid-prefix state requests were observed and corrected; Windows retest of input validation and settings restoration passed, and the owner confirmed the USGS imagery build had already succeeded. GSI build was reported slow; cause not established.

- [x] Windows regression checks completed: imagery generation, Alaska refusal, Topo and GSI generation, invalid-name handling and settings restoration.

### Florida Keys screenshot rights review (2026-12-10)

- [x] Confirmed [Florida 2021 USDA NAIP imagery exists](https://coast.noaa.gov/htdata/raster4/imagery/FL_NAIP_2021_9572/) and [USGS NAIP imagery is public domain](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer).
- [ ] The existence of NAIP does not establish which source the cached Imagery Only service actually used in the browser screenshots or generated AT5 device screenshots, including fallback imagery. [USGS describes scale-dependent sources](https://www.usgs.gov/faqs/what-are-urls-imagery-services-national-map-and-are-they-cached-or-dynamic). Seek confirmation from the [National Map service desk](https://www.usgs.gov/faqs/how-can-i-submit-a-question-or-report-issues-regarding-national-map-products-and-services) (tnm_help@usgs.gov) for bounds 24.88, -80.73, 24.97, -80.60, ZL16 and surrounding preview imagery. The owner sent the inquiry on 2026-12-10. The two aerial screenshots and README references were removed from the current feature branch pending a reply; the device test record is retained. Historical commits may still expose those files because the repository is public. On 2026-12-10 the feature branch history was rewritten and both files were verified absent from reachable history of all normal branches and tags. Old commit URLs, internal PR references, caches and third-party copies may remain.

- [x] Removed both aerial screenshot files and references from the current feature branch; retained Topo screenshots and the imagery test summary.
- [x] Removed both files from reachable history of all normal branches and tags (49 commits rebuilt; main, develop and existing tags unchanged).
- [ ] If necessary, ask GitHub Support about residual old commit URLs, internal PR references and caches. Removal of third-party copies cannot be guaranteed.

## Provider separation and regression testing

Provider-specific URLs, download rules, display settings and credits are registered in `map_providers/`. GSI, USGS, NRCan (CBMT), EOX and Manitoba have separate modules. Register new providers and add corresponding provider tests. Changes to shared tile acquisition, raster generation or IMC invocation require an impact check across all providers.

During development, run the tests locally (baseline environment: Python 3.12, Pillow 13.0.0 and Node.js 22).

```sh
python -m pip install -r requirements.txt "Pillow==13.0.0"
python -m unittest discover -v
node test_provider_ui.js
node test_provider_ui.js --test
```

- Fixed synthetic tiles cover all six basemaps and depth contour combinations across Japan, the US and Canada (10 cases). Tests compare decoded PNG pixels, KML, PGW, generation metadata, request URLs and source notices. No real map services or IMC are invoked.
- The actual UI JavaScript is tested with substitute DOM, Leaflet and network interfaces, covering all basemap switches, contours, coordinates, zoom restrictions, rights confirmation and language.
- The fixture `test_fixtures/provider_baseline.json` records results from before the refactoring. Review differences and update the fixture only for intentional behavior changes.

The regression workflow runs when a non-draft code-changing pull request targeting develop is opened, reopened or marked ready for review, or when manually dispatched. Ordinary commits, pushes, additional commits to PRs, periodic schedules and documentation-only PRs do not trigger the tests. If code changes after review starts, test the latest commit locally or manually. Before merging into main, confirm that the code matches the tested develop version; retest differences if necessary. Manual dispatch becomes available once the workflow exists on the default branch. Direct merges also require prior local tests. The release-tag workflow is independent.

### Windows and device checks

- Generate and display new providers and changed image, coordinate or IMC-output behavior on Windows and an Elite Ti2 or other target device.
- Prior device results can be reused when fixed-input results for existing providers match and there is no impact on IMC settings or shared conversion behavior. Prioritize the changed providers and document why repeating all existing device checks is unnecessary.
- If shared IMC handling, coordinate conversion or image compositing changes, repeat representative existing device checks according to the impact.
- Automated tests do not guarantee live service coverage, third-party rights, IMC on Windows or on-device display. Verify these separately before publishing a new provider.

### Device-test mode

For development/device testing, double-click `Test_AT5_Map_Builder.bat` or run `Start_AT5_Map_Builder.bat --test`. A device-test mode notice appears above the UI controls. Normal startup does not apply test presets; this mode is documented here rather than in the end-user README.

At startup and whenever the basemap changes, the provider module's `test_preset` populates the area, AT5 filename prefix, output zoom and contour setting. All fields remain editable as in normal mode. Press Enter to apply manually entered coordinates; adjust the prefix, zoom, contours, destination and editable PowerShell command as needed. No build starts automatically. Click Run in PowerShell to invoke the same build path used in normal mode. Existing imagery rights confirmation and other restrictions remain in effect.

| Basemap | Test prefix | ZL | Contours | Test area |
| --- | --- | --- | --- | --- |
| GSI Standard | TestJP16Lake | 16 | ON | Lake Ashi vicinity |
| GSI Aerial | TestJP16IMG | 16 | OFF | Kanagawa coast |
| USGS Topo | TestUSGS16 | 16 | OFF | Florida Keys |
| USGS Aerial | TestUSGS16IMG | 16 | OFF | Florida Keys |
| NRCan CBMT | TestCBMT16Lake | 16 | ON | Gull Lake, Manitoba |
| EOX Satellite | TestCAIMG16Lake | 16 | ON | Gull Lake, Manitoba |

Presets use small areas to reduce download and processing time. Verify live coverage, contours and device display separately. To test the full Lac du Bonnet / Lee River requested extent, alternative zoom levels or contour combinations, edit the inputs and use a different prefix.

IMC paths, destination, language and coordinate format are read from the normal settings at startup. Test edits are kept only in memory, never written to the normal settings file, and reset on a fresh test-mode launch. Working directories use `map-test-ui-` instead of `map-ui-`. The AT5 copy destination is inherited; rebuilding with the same prefix replaces matching AT5 files, so never reuse a production map's prefix for testing. To return to normal mode, launch `Start_AT5_Map_Builder.bat`.

For README screenshots, press F8 in the browser to hide the device-test notice and suspend automatic area, output zoom and contour test presets on basemap changes. The provider-specific test prefix is still applied on each basemap change to avoid overwriting other test maps, and remains editable afterwards. Otherwise, switching basemaps behaves like normal mode (including normal default areas when switching to another region). Press F8 again to restore the notice and resume automatic presets. Pressing F8 itself does not modify the current inputs. Settings and working-directory isolation remain active. Reloading the page or restarting the tool restores the notice and automatic presets. F8 is not assigned in normal mode.

## Version 0.6.0 — Argentina and Uruguay release preparation (2026-12-21)

- [x] Owner's ZL16 device-test photos confirm AT5 display of IGN standard, EOX satellite, IDE standard and IDE aerial imagery on Elite 7 Ti2. Test areas: Buenos Aires and Montevideo, Río de la Plata. AR EOX is retained as a low-detail option; no depth contours are included.
- [x] Reviewed [IGN's published data licensing policy](https://www.ign.gob.ar/descargas/tyc3.html). The owner opted to proceed with experimental support under the published terms rather than wait for individual permission. Tile-specific offline conversion terms remain unconfirmed; retain the terms confirmation step and source notices, and address any provider objections. No official endorsement is claimed.
- [x] Reduced normal initial areas to avoid immediate failure from the 1,000-native-tile limit at supported zooms; test presets unchanged. Updated the IGN confirmation text and source notice; only the corresponding expected notice digest was updated after reproducing the original digest from the previous notice.
- [x] Added six owner-supplied web preview and device photos to both READMEs with source credits, under the release policy above. EOX photos omitted due to low detail.
- [x] Local regression on the latest code passed on 2026-12-21: Python unittest (34 tests), node test_provider_ui.js and node test_provider_ui.js --test (all 12 map providers). Python 3.12.16 / Pillow 13.0.0 / Node.js 24.24.0. No new Windows/IMC device build or GitHub Actions run was performed.
- [ ] Merge to develop/main and verify the automatic v0.6.0 tag when ready. Do not distribute generated AT5 or tile cache files.
