# Owner install options with stock Lineage checks

**Leave Store installs disabled.** The next useful direct test is a publisher-signed **base APK** that declares `REQUEST_INSTALL_PACKAGES`. No such candidate has been verified. A user can install a standalone app separately from a trusted publisher where available. That does not provide Play delivery, licensing or updates.

## Can another release fix it?

* The [authenticated snapshot review](play-installer-identity.md) found only privileged `INSTALL_PACKAGES` among the two installer permissions in Store 85312740. The frozen Lineage parser processes `uses-permission` in the base. Its split parser handles only a top-level `application` and sends other tags to unknown-tag handling. Another language or feature split cannot supply this declaration. See `frameworks/base/core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java` lines 776–833 and 1111–1131.
* Rechecking the [signed catalog](https://apps.grapheneos.org/metadata.1.0.sjson) snapshot dated December 21, 2026 found one later Store, 85354840, requiring system companion 1011 or newer. Its authenticated base also lacks the ordinary request and exceeds the [local cap](play-config-path.md).
* [GrapheneOS documents source approval and user consent](https://grapheneos.org/usage#sandboxed-google-play). Its [Android 16 QPR2](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L10-L22) and [17 QPR2](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L10-L22) system-server parsers add requests for installation, deletion and unattended updates. A [separate client hook](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/PlayStoreHooks.java#L100-L173) handles pending confirmation. Handling a prompt supplies none of those declarations. Overlay7 keeps `services/core/java/com/android/server/pm/ext/PackageHooksRegistry.java` on default parsing.

## Why a one-shot handoff cannot fix Store

Paths here are relative to frozen `frameworks/base`.

* `packages/PackageInstaller/src/com/android/packageinstaller/InstallStart.java` lines 158–181 and 238 and `v2/model/InstallRepository.kt` lines 183–195, 258–285 and 371–393 check the ordinary source before staging a content URI. See also `v2/model/PackageUtil.kt` lines 167–188. A URI grant supplies file access. It does not confer [installer eligibility](https://developer.android.com/reference/android/content/pm/PackageManager#canRequestPackageInstalls()).
* [Requiring confirmation](https://developer.android.com/reference/android/content/pm/PackageInstaller.SessionParams#setRequireUserAction(int)) controls the next step for an eligible source. Transferring a session to an ordinary helper also fails. `services/core/java/com/android/server/pm/PackageInstallerSession.java` lines 2846–2858 requires the destination to hold `INSTALL_PACKAGES`. Recreating a Store session under a helper UID would change the attributed source. Do not relay Store files, commands or sessions.

## Upstream behavior

The reviewed [GrapheneOS package parsing hook](https://github.com/GrapheneOS/platform_frameworks_base/blob/8ab3a4edc2c7560cc90a8e86878f2424a37a58c1/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L11-L23) adds requests for installation, deletion and updates without user action when parsing Play Store. Our preview uses the default parser. Copying the three requests would affect other Android decisions documented in the [declaration replay](play-request-declaration.md). Keep them out of this trial. Any publisher-provided request would still need [Android's ordinary source approval](https://developer.android.com/reference/android/content/pm/PackageManager#canRequestPackageInstalls()) and independent verification of the installer.

The [parser fixture](play-installer-eligibility.md) covers SDK and feature filtering of future declarations. Run it alongside a fresh signed manifest review.

## Practical next checks

1. On the next independently authenticated catalog review, check the base manifest and target first, including any SDK bounds on the permission. Stop if absent. If present, require full signer history, split integrity, companion and policy compatibility before testing an actual fresh confirmation, cancellation, source revocation and update ownership. A matching signer alone cannot establish any of these.
2. For an independent install, prefer an existing [publisher distribution channel](https://developer.android.com/distribute/marketing-tools/alternative-distribution). In frozen `packages/apps/DocumentsUI/src/com/android/documentsui/AbstractActionHandler.java` lines 422–432 and 590–612, Files opens a selected standalone APK via the system viewer, with separate handling for Downloads. Keep Android's source attribution, restrictions and confirmation. Check the exact publisher and signing certificate. If source approval was enabled temporarily, turn it off again under **Settings → Apps → Special app access → Install unknown apps**. A single file selection does not expire source approval. Do not open an isolated base from a required split set.

## Offline check of Store 85354840

The [official base](https://apps.grapheneos.org/packages/com.android.vending/85354840/base.apk) matched the authenticated historical catalog at 63,913,374 bytes and SHA-256 `99e272eb43df794fb96c5c60ca5dfc0b7b96b16465e120b00eda374c559ea272`. At API 36, apksigner verified v3, the source stamp, one current signer and the exact [previously reviewed two-certificate lineage](../../scripts/play-merge/play-apks.py). The stamp alone does not establish publisher identity.

The base identifies `com.android.vending` version 85354840 (53.5.48-34), minimum SDK 34, target 37. Both aapt2 manifest and permissions dumps agreed on 145 requests. They include privileged `INSTALL_PACKAGES` and `DELETE_PACKAGES`. The ordinary install and delete requests and `UPDATE_PACKAGES_WITHOUT_USER_ACTION` are absent. The manifest's emergency installer field concerns updating the Store itself. It confers no authority to install other apps. See frozen `frameworks/base/services/core/java/com/android/server/pm/PackageInstallerSession.java` lines 1069–1092.

Run the [offline check](../../scripts/play-merge/installer-base/check.py) from the repository root with Python 3.11+, cryptography, the frozen Linux checkout and private local inputs.

```sh
python3 -IB scripts/play-merge/installer-base/check.py "$FROZEN" "$PLAY_CATALOG" "$NEWER_STORE/base.apk"
```

The check accepted the exact signed base and rejected 85312740 as a negative control. No required ABI split was downloaded or checked. This base alone is incomplete. No APK code ran, no device was tested and the existing release policy is unchanged.

The [Owner package observer](play-installer-source.md) repeats this check on Android 16’s parsed and finalized Store package. It also tests stale identity, same-length split substitutions and policy revocation during the last package lookup.
