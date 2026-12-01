# 1.1.68 publication verification

[PR #148](https://github.com/pmeglaw/ibm-design-language-plugin/pull/148) corrects the shell recipe and the companion Seat Planner evaluation method. The [release](https://github.com/pmeglaw/ibm-design-language-plugin/releases/tag/v1.1.68) resolves to `0ea78317c367db2af1aba6526fdd0643a00520b8`. All eight [package and browser jobs](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46764725497) and both [adapter and reference jobs](https://github.com/pmeglaw/ibm-design-language-plugin/actions/runs/46764725580) passed on that commit.

Both new regressions failed on the immutable 1.1.67 release. The shell recipe gave Next.js 16.3.6 where the lockfile resolved 16.4.5. The evaluation guide omitted typography-and-color from the list copied by the adapter. The same tests passed on the corrected references. The older shell target and three-skill evaluation remain identified as historical.

All four downloaded assets matched the tag. The 194 files in the ZIP matched the release manifest. The ZIP SHA-256 is `a9db4c346a94aa640b9c96ec06b7efd5253f5ba320d40c15d834f3dbc90db942`. See the [installation receipt](INSTALLATION-1.1.68-VERIFICATION-2026-12-01.md) for destination verification.
