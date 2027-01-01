# Core first launch without Google Services Framework

**Keep the disabled preview unchanged.** For a clean Android 16 Owner test, plan for Core without installing a separate GSF package. A historical GSF or shared UID requires a different migration review. No installed state was read. [Release eligibility](play-config-path.md) remains closed independently.

## Fresh install versus upgrade

The [offline replay](../../scripts/play-merge/gsf-first/replay.py) verifies the dated [signed snapshot](play-config.md), including publisher history, then reads ARM64 Core 263234035 (minimum 35, target 37). The manifest declares `com.google.uid.shared`. Its sharedUserMaxSdkVersion integer has default 0 and v36 value 35. None of the other eleven verified splits overrides the inspected resource IDs.

| Scenario | Result from pinned source branches |
| --- | --- |
| Fresh API 36 | 35 < 36, leaving shared UID. Install ignores the shared declaration. Installed PackageInfo reports null sharedUserId. |
| API 36 update after leaving | Still ignores the declaration. |
| API 36 update with existing shared setting | The install branch keeps the shared declaration. Treat as unsupported, even if only Core is visible. |
| Fresh API 35 comparison | Default zero does not mark the package as leaving. |

These results assume successful installation and the default new-install-only strategy. See `ParsingPackageUtils:1231`, `InstallPackageHelper:4284`, `PackageInfoUtils:267`, and `SharedUidMigration:64,80–86` under the [pinned frameworks/base paths](../../scripts/play-merge/gsf-first/pins.sha256). Check [installed identity](play-sdk-identity.md) separately. An archive declaration alone cannot establish live UID ownership.

Core declares enabled, exported providers for `com.google.settings` and `com.google.android.gsf.gservices`. Both declare write permissions and the latter also declares a read permission. A new install checks provider collisions (`InstallPackageHelper:4866`, `ComponentResolver:780`). Another package holding either authority conflicts. The same package passes that particular check. The donor comment at `GsfParsingHooks:56` describes pre-35 GSF retaining providers after an upgrade and 35-era GSF becoming code-free. No historical GSF package was verified here. The staged registry returns default hooks and PackageExtInit.run leaves default metadata. Keep collision checks intact. The staged `PackageInstallerSession:4906` even rejects GSF by name. This affects installation independently of the dormant runtime gate and cannot prove that GSF was always absent.

## Migration risk

`Instrumentation:1361,1387` calls the disabled `GmsCompat.maybeEnable`. Consequently `ContextImpl:3023` takes ordinary package-context lookup. The donor comment at `GmcPackageManager:614` describes a Core database migration crash on missing GSF. That report motivates testing. It does not establish that this version crashes. An SDK companion cannot intercept framework context creation inside another app.

Exercised separately, the helper ignores unrelated callers and package names. For Core requesting GSF it returns Core's own context on NameNotFound **before checking shared UID**. Visible GSF also yields self for nonshared Core. Shared Core with visible GSF falls through to stock lookup. A failed Core lookup after finding GSF throws. The helper receives no context flags.

This Core declares QUERY_ALL_PACKAGES (`AppsFilterUtils:51`, `AppsFilterBase:487`). Filtered visibility is a stress case. A failed flags-zero lookup still cannot exclude retained data, other users or past installations. Do not use that exception alone to authorize fallback.

**Next test** after version and trust blockers clear, use a disposable clean API 36 system and record only whether a verified ordinary Owner Core actually requests GSF at startup, its flags and failure category. Keep stock behavior first. If reproducible, evaluate a narrowly scoped framework fallback only for that confirmed invocation with authoritative clean history, unshared identity, no GSF or retained state, and no provider conflict. Keep ambiguous, legacy, cross-user and unrelated calls on stock behavior. Avoid installing a placeholder or suppressing providers.

## Repeat offline

From the project root, point the variables at the frozen source, existing Lineage output, disabled joint7 preview, reviewed catalog and private scratch directory respectively.

```sh
python3 -IB scripts/play-merge/gsf-first/replay.py "$FROZEN" "$OUT" "$JOINT" "$CATALOG" "$SCRATCH"
```

Passed 21 cases across UID decisions (4), disabled context dispatch (2), isolated helper (7), session guard (2) and authority checks (6). The runner compiles extracted Java methods and fragments in temporary storage with host doubles for Android objects, resource selection, installed state, lookup and provider maps. It runs no Google code and makes no system changes. Full PackageManager, database migration, real visibility, restored data and first launch remain untested.
