# Development and release process

## Versions and tags

The version number is managed in the root `VERSION` file. Use a value such as `0.1.0`, without the leading `v`.

When a commit that changes `VERSION` is pushed to `main`, GitHub Actions validates the value and automatically creates a Git tag such as `v0.1.0` pointing to that commit. Normal version updates do not require manually creating a tag.

To tag the current commit without changing `VERSION` (for example, for an initial publication), open the Actions tab, select the workflow labeled 「VERSIONからリリースタグを作成」 (Create release tag from VERSION), choose the `main` branch and run it manually. The tag points to the current commit on `main`.

Automatic execution occurs only when a push to `main` changes the root `VERSION` file. Changes only to source files, README files or workflow definitions do not trigger it. Manual execution creates a tag only when `main` is selected.

The workflow uses the `GITHUB_TOKEN` with `contents: write` permission limited to that job. It does not use a personal access token or additional credentials, and does not change repository-wide permissions.

### Duplicate tags

If the same tag already points to the same commit, rerunning succeeds. If the tag points to a different commit, the workflow fails without overwriting it. Change `VERSION` to a new, unused version.

This workflow creates a Git tag only. It does not automatically publish a GitHub Release with release notes or downloadable files.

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
- Verify official attribution, underlying data providers, and region-specific usage terms for both USGS services, including conditions for publishing and creating derivatives from third-party data referenced by the services.
- Confirm that attribution, build parameters and usage notices can be kept alongside the AT5 files and are documented in the README and English user guidance.
- Recheck the official links in [Map data, rights, and safety notice](./DATA_AND_SAFETY.md#map-data-rights-and-safety-notice) immediately before publication, and record the verification date and any changes.
- Explain in Japanese and English that map accuracy and navigation safety are not guaranteed, and that users must verify attribution, applicable regional laws and the display on their own device.

These are publication-readiness checks. Disclaimers and attribution are not substitutes for required permissions or procedures and do not eliminate all legal liability. If terms remain unclear, exclude the affected area from publication or obtain professional advice before publishing.

[日本語版の開発・リリース手順](./RELEASE_PROCESS.md)
