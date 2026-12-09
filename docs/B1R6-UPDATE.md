# b1r6 — adaptive upstream Windows build audit and shared action migration

Date: 2026-12-09. Mode: PORTABLEAPPS only. Baseline: user-confirmed b1r5.

## Observed failure

User log `logs_130364580254.zip`, step 9: old source audit requires
`setup-scripts/setup_cxfreeze.py`. v5.7.8 no longer has this obsolete file.
Earlier steps succeeded, including official binary verification and exact
source checkout. Official archive SHA-256 in the supplied log:
`6ad6bc2e437179255f868dec43327407611880d5da36dc57282d86fad288de26`.
The run did not reach staging, launcher compilation or installer generation.

## Source evidence (reviewed through GitHub)

- https://github.com/oop7/YTSage/releases/tag/v5.7.8
- https://raw.githubusercontent.com/oop7/YTSage/v5.7.8/.github/workflows/build-windows.yml
- https://raw.githubusercontent.com/oop7/YTSage/v5.7.8/ytsage/utils/ytsage_constants.py
- https://raw.githubusercontent.com/oop7/YTSage/v5.7.8/ytsage/core/ytsage_ffmpeg.py
- https://raw.githubusercontent.com/oop7/YTSage/v5.7.8/ytsage/utils/ytsage_config_manager.py
- https://raw.githubusercontent.com/oop7/YTSage/v5.6.5/.github/workflows/build-windows.yml
- https://raw.githubusercontent.com/oop7/YTSage/v5.6.5/setup-scripts/setup_cxfreeze.py

v5.7.8 builds a standalone PySide6 application with Nuitka; the workflow
renames the executable and bundles FFmpeg/FFprobe beside it in a flat ZIP.
No new compilation of upstream is necessary in PORTABLEAPPS mode. Windows
still resolves its application data from LOCALAPPDATA and config manager still
honors YTSAGE_DOWNLOAD_PATH / YTSAGE_DOWNLOAD_DIR. The FFmpeg fallback still
contains a persistent PATH mutation. Preserve the bundled helper requirement.
The full official distribution is extracted, not just the EXE; no assumptions
about the old lib/ layout are imposed. The launcher and Data layout are
unchanged byte for byte from b1r5. Unknown future layouts fail closed.
The guard checks reviewed markers, not complete semantic or runtime behavior.
The GitHub runner will perform the full tagged-tree scan, including detection
of new setx mentions. Local network access prevented cloning the actual tree
for an end-to-end source audit test. The new tests use controlled fixtures.

## Shared actions

- https://github.com/vhick/Portable-Package-Builder/releases/tag/v1.1.1
- https://github.com/vhick/Portable-Package-Builder/blob/v1.1.1/action.yml
- https://github.com/vhick/Portable-Package-Builder/blob/v1.1.1/scripts/build.ps1
- https://github.com/vhick/Portable-Package-Builder/blob/v1.1.1/nsis/community-installer.nsi
- https://github.com/vhick/portable-release-publisher/releases/tag/v1.1.1
- https://github.com/vhick/portable-release-publisher/blob/v1.1.1/action.yml

Both workflows pin the release commits (with v1.1.1 comments):
- Package Builder: 8bb85bdd4c9f6a75920d626b99a67d77539b509a
- Release Publisher: cb64f86ac2d8c67506db5832de07f9ff58cbeaeb

Package Builder now uses its explicit custom-installer-file / custom-installer-sha256
outputs. Its custom installer checks the root launcher separately, so running-exe
now points to the actual App\YTSage\YTSage.exe child. The custom installer still
excludes Data and uses transactional managed App/Other/root-launcher replacement.
This does not prove an installed upgrade passes. Back up Data and any custom files
in App/Other first; nested junctions are not supported. The publisher was already
v1.1.1 in b1r5; only its reference pin changes, not its release policy.
The official engine and both mode are intentionally not enabled: the request is
an upgrade of the shared action, not an explicit request to enable official.
The shared action offers bundled PortableApps Installer 3.9.26 but no claim
is made about official compatibility or execution of this application's package.

## Deploy

Extract full b1r6 kit into the existing builder repository, replace files,
commit and push. Run the full workflow using `v5.7.8` to reproduce the failed
version or `latest` for normal use. Do not use installer-only for this failed
run, because its validated ZIP did not exist. A successful run will produce
`YTSagePortable_5.7.8_b1r6.zip`,
`YTSagePortable_5.7.8.0_custom-nsis-r1.paf.exe`, and `SHA256SUMS.txt`.
Release tag contains upstream and builder commit prefixes. No new Windows build,
installer execution, release publication or manual runtime test occurred locally.
