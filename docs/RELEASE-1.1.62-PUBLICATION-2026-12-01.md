# 1.1.62 publication verification

[PR #136](https://github.com/pmeglaw/ibm-design-language-plugin/pull/136) fixes the standalone touch-target helper and adds a Chromium regression for adjacent buttons. The [GitHub release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.62) and tag `v1.1.62` identify commit `47287cc9a2461de8881eef9615ea4612d9ffc078`. The [Windows, Linux and browser checks](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46733602117) passed on that commit.

All four downloaded release assets matched the files from the tagged commit. All 180 ZIP entries matched the manifest. The archive SHA-256 is `2dcf870d71cccb14905f3c5f629872b7dc00930cdadc03fcca2a981ff61937d3`.

With the frozen 1.1.61 CSS, a click one pixel inside the first button’s right edge activated the second. With 1.1.62, both buttons received their own left- and right-edge clicks in left-to-right and right-to-left layouts. These results cover Chromium pointer input. See the [installation receipt](INSTALLATION-1.1.62-VERIFICATION-2026-12-01.md).
