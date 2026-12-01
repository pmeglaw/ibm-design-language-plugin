# 1.1.66 publication verification

[PR #144](https://github.com/pmeglaw/ibm-design-language-plugin/pull/144) adds a worked seat move, a paired guidance case and a browser regression for the single-pointer alternative to dragging. The [GitHub release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.66) and tag `v1.1.66` identify commit `ad39e992e82645c34ea1dae0ed52176f5b7ccb71`. The [Windows, Linux and browser checks](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46754070298) passed on that commit.

All four downloaded release assets matched the tagged files. All 181 files in the ZIP matched the manifest. The archive SHA-256 is `457000e7a52fb8bc13e6160ec6006aac65348bdfce74c9fcb918d9e91ec89293`.

On both synthetic maps Chromium moved B-12 from Aisle to Window with drag and with the keyboard. Taps left B-12 at Aisle on the missed map, triggering the finding. On the corrected map, tapping B-12, Move and Window moved B-12 to Window. A-01 stayed at Door in every trial. The corrected test failed before the tap action was enabled and passed afterward. These observations cover browser input on the synthetic maps. The [installation receipt](INSTALLATION-1.1.66-VERIFICATION-2026-12-01.md) records package and guidance verification.
