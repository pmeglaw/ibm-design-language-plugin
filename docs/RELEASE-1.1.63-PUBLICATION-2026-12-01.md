# 1.1.63 publication verification

[PR #138](https://github.com/pmeglaw/ibm-design-language-plugin/pull/138) constrains the standalone modal to the overlay and lets the body scroll. The [GitHub release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.63) and tag `v1.1.63` identify commit `22e9f35f8a8294680ac582dcc8d3975ea9f24452`. The [Windows, Linux and browser checks](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46738846260) passed on that commit.

All four downloaded release assets matched the tagged files. All 180 files in the ZIP matched the manifest. The archive SHA-256 is `afa012b8bf257f7bc0ead31389a608763c882fc09914e21c33b5796fd60655ad`.

At 320 × 568, the 1.1.62 heading was entirely outside the viewport. On 1.1.63, Chromium kept the heading, Cancel and Save fully visible while the test scrolled the body and tabbed through eight fields. Save submitted all eight edited values, and Cancel reset each field. The same regression passed against the [installed plugin](INSTALLATION-1.1.63-VERIFICATION-2026-12-01.md).
