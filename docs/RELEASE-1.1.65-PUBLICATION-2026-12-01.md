# 1.1.65 publication verification

[PR #142](https://github.com/pmeglaw/ibm-design-language-plugin/pull/142) includes the required siblings in specialist evaluation packets and documents direct preparation. The [GitHub release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.65) and tag `v1.1.65` identify commit `3a75a1ccd76a8c8f39539b95d5e051783850081c`. The [Windows, Linux and browser checks](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46749894389) passed on that commit.

All four downloaded release assets matched the tagged files. All 180 files in the ZIP matched the manifest. The archive SHA-256 is `a5bbc44a02551f963e776daafa35eda909de8939012a603278592824a1f2648b`.

The prepare regressions reproduced both failures on the frozen 1.1.64 archive. Typography exited on a missing reference and Seat Planner returned a packet without either required companion. On 1.1.65, all four packaged entry points prepared successfully. File comparisons verified 175 files in the typography packet and 177 in the Seat Planner packet, including their selected entry points, both companion workflows and the required references. The same regression passed against the [installed plugin](INSTALLATION-1.1.65-VERIFICATION-2026-12-01.md).
