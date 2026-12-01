# 1.1.64 publication verification

[PR #140](https://github.com/pmeglaw/ibm-design-language-plugin/pull/140) changes two theme color roles used by standalone button labels. The [GitHub release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.64) and tag `v1.1.64` identify commit `b539d9afa9b9a966e18102f7977c905a252725d3`. The [Windows, Linux and browser checks](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46742485393) passed on that commit.

All four downloaded release assets matched the tagged files. All 180 files in the ZIP matched the manifest. The archive SHA-256 is `97ca49ea38817051d07067e5d96ed033ffdd349e08706547bf22a13eff4676fa`.

On Gray 100, the tertiary hover label rose from 1.10:1 to 16.45:1, and the danger ghost label at rest rose from 3.62:1 to 5.40:1. Chromium checked the unrounded 4.5:1 threshold at rest, on hover, with keyboard focus and during pointer and keyboard presses. Using styles extracted from the frozen 1.1.63 ZIP, four dark-theme cases failed and four light-theme cases passed. All eight passed on 1.1.64. The same regression passed against the [installed plugin](INSTALLATION-1.1.64-VERIFICATION-2026-12-01.md).
