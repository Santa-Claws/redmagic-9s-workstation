# Owner-only Play updates

**Blocked for the reviewed pair.** No compatible Core candidate survives the pinned caps on this device. The disabled preview also rejects every ordinary installer for Core and Store. This is a host assessment of a disabled preview. It establishes nothing about installed packages or current phone behavior.

The caps below are local release requirements for this port. Android 16 upstream uses them for [Store-origin version changes](play-process-generation.md) with a same-version exception. It handles its trusted distribution channel separately. The startup predicate is independent. [Later upstream changes](https://github.com/GrapheneOS/platform_frameworks_base/commit/c595e3dfa34d0cf4d612caad7e3e80cc71d2057f) do not qualify either historical pair for this build.

The [exact catalog trial](play-catalog-trial.md) verifies the signed historical selection and all 20 cached APKs together. It reproduces this refusal even with a complete matching local set.

## Reproduce offline

Use the reviewed overlay4 tree and the private directory containing the two metadata inputs from [the configuration audit](play-config.md). No APKs are needed. Run from the repository root with Python 3.11+ and cryptography.

```sh
python3 -IB scripts/play-merge/update-policy/test.py
python3 -IB scripts/play-merge/update-policy/audit.py "$TREE" "$PRIVATE_CATALOG"
```

Exit zero means the recorded blockers were reproduced. Neither command gives installation approval. The audit pins four preview files and reuses [play-index.py](../../scripts/play-merge/play-index.py) to verify the recorded signed snapshot and evaluate every stable SDK 36 ARM64 variant assuming enabled system companion 1009. This assumption gives an upper bound on availability. The actual runtime remains disabled. Dynamic dependencies and binary verification are separate gates.

| App | Reviewed version code | Config 170 limit | Stable static candidates within limit |
| --- | ---: | ---: | --- |
| Core | 263234035 | 245099999 | None |
| Store | 85312740 | 84459999 | 84251530 |

The [pinned version map](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/gmscompat_config) selects row 1008. The only older ARM Core in this snapshot ends at API 34. Other older Core variants target x86. The older Store still depends on Core and has no binary review here. Neither downgrading nor selecting companion 1011 solves this mismatch. The caps originated in Store-session policy. Applying them to an ordinary independent updater is an explicit conservative project choice. The upstream catalog can publish higher numbers via its own channel. Its signature does not establish compatibility with our port. Wait for a reviewed configuration and compatible binaries, then revalidate the complete set. Never change the comparison to accept the current pair.

## Distinct installer constraints

* **Updating Core or Store.** The disabled preview’s `PackageInstallerSession.java` after package parsing requires Shell identity including the original installer UID. It also denies GSF. A normal updater cannot satisfy this check. The inactive Store hooks and parcel field `maxAllowedVersion` provide no server-side cap enforcement here. An approved future design would need a separate narrowly scoped server-side decision that validates the sealed session, actual parsed name and long version, Owner user, current and original installer identity, and trusted release policy. Never trust an app-supplied maximum. Keep the preview unchanged.
* **Store installing other apps.** Local AAPT2 inspection of all 19 previously verified APK manifests found no REQUEST_INSTALL_PACKAGES declaration. Store requests INSTALL_PACKAGES, which an ordinary package cannot rely on receiving. The disabled preview’s `PackageHooksRegistry.getParsingHooks` returns DEFAULT, leaving the donor Store request-permission addition inactive. Frozen PackageInstaller’s `InstallStart.java` and v2 `PackageUtil.isInstallPermissionGrantedOrRequested` require the ordinary request for an untrusted modern caller. Thus an independent updater for the two Google packages alone cannot deliver a functional Store. Any future compatibility treatment must preserve Android’s source approval and user confirmation.
* **Runtime and dependencies.** The signed metadata couples Core and Store and expects a configuration holder. The preview embeds configuration instead. Validate this dependency explicitly before considering deployment. Resolve [sender ownership](play-send-policy.md), companion trust, app identity, parser and configuration gates separately. A successful host audit cannot activate Play.

## Proposed constrained path for a future compatible pair

1. Use an ordinary dedicated updater scoped to Owner. Require a trusted first install and continuity of its exact package and signing identity, a private UID, no shared users, and no transfer of session ownership. Only request ordinary installation access. Exclude silent update permissions, privileged package grants, device policy, preapproval, Shell and root. Restrict package queries to the required names. Android package code can be shared across users, so a single user-scoped session alone cannot isolate a version change. Before permitting an update, require trusted system-side evidence that neither target is present for any other user. Ordinary apps lack reliable cross-user inventory.
2. Require a reviewed signed release binding the exact pair, config, companion, platform, ABI and split digests. Verify upstream signed metadata independently. Persist the highest authenticated timestamp and digest across restarts, reject older and conflicting equal-time records, and define trusted recovery after data loss plus a freshness deadline. The existing offline checker has no persistent state. Validate complete split sets, exact long versions, Google signing history and current signer for each APK with [the separate APK review](play-config.md#offline-verification-of-the-1009-candidates). Preserve original signatures and Android’s own reconciliation and downgrade checks. Never execute or repack downloaded code during verification.
3. Compare the entire proposed pair against verified installed versions, including an unchanged peer. Require both versions within bounds, at least one increase and no regression. Submit only changed packages. Require an unchanged peer to match the reviewed release exactly. Same-version replacement and split repair are out of scope. First installation needs its own dependency and permission-owner tests.
4. In the foreground, require Android’s per-source approval and [USER_ACTION_REQUIRED](https://developer.android.com/reference/android/content/pm/PackageInstaller.SessionParams#setRequireUserAction(int)) on every package session. For two changes use [atomic multi-package installation](https://developer.android.com/reference/android/content/pm/PackageInstaller.SessionParams#setMultiPackage()). Validate all children and their parent. Accept only trusted installer confirmation for the corresponding owned session, including each pending child. Stop on denial, cancellation, unknown status or changed state. Never treat the first confirmation as approval of both packages. Wait for terminal success and verify actual installed versions and identities again. Remove source access when unnecessary given the [installer storage implications](play-installer-safety.md).

Frozen Lineage references under `frameworks/base/services/core/java/com/android/server/pm/` include `PackageInstallerService.java` around 815–840 for caller attribution and flag filtering, `PackageInstallerSession.java` around 1118, 2884, 2971, 4134 and 5463 for user action and child rejection, `ReconcilePackageUtils.java` around 179 for Android signature checks and `InstallPackageHelper.java` around 2921 for downgrade handling.

## Checks and gaps

Three synthetic groups passed with 36 pair comparisons covering exact limits, one-step excess, both catalog pairs, unchanged peer, reinstall, mixed downgrade and malformed or absent versions. Independent in-memory changes to the configuration, installer session source, signed snapshot and key-source file were rejected. The version model returns at most “needs independent review.” It does not implement identity checks, state persistence, live consent, APK verification or installation. Before any product use, exercise wrong signers, stale policy, partial splits, another user, owner changes, each child cancellation, interruption and post-install recovery on an isolated test product. No live installation was attempted.
