# Store visibility and expansion-file access on Android 16

**The reviewed Google-signed Store cannot act as an ordinary installer on stock Lineage.** The historical seven-file release 85312740 requests INSTALL_PACKAGES and QUERY_ALL_PACKAGES. The first requires privileges absent from an ordinary user install. None of the seven manifests contains REQUEST_INSTALL_PACKAGES. Our [ordinary session review](play-ordinary-path.md) covers the resulting installer rejection and why another source cannot adopt that session.

A later Google-signed release explicitly declaring REQUEST_INSTALL_PACKAGES could qualify for further review. Check every selected split, the signing lineage, version limits, installer session ownership, source approval and actual confirmation behavior. A publisher-signed update alone cannot guarantee confirmation for every subsequent update. Until then, the available ordinary route is an independent source delivering its **own** authorized files using its own declared request and sessions. Retain Android's unknown-source choice, restrictions, package signature checks and system prompts. That route cannot deliver the Store's private downloads or establish Store functionality.

## Independent effects

| Decision | Evidence in the frozen checkout | Consequence for Owner |
|---|---|---|
| Visibility | Under frameworks/base/services/core/java/com/android/server/pm, AppsFilterUtils.requestsQueryAllPackages inspects requested names. AppsFilterBase lines 478–490 skip the normal app filter for this declaration, including shared callers. | Broad visibility of ordinary installed packages already follows from QUERY_ALL_PACKAGES. Denying installer access leaves this visibility intact. Other user, component and data protections still apply. [Android visibility guidance](https://developer.android.com/training/package-visibility/declaring) describes this broad query permission. |
| Source approval | Settings appinfo/ExternalSourcesDetails sets OP_REQUEST_INSTALL_PACKAGES. StorageManagerService.getMountModeInternal checks granted INSTALL_PACKAGES or an allowed source operation on **any** package in the UID. | An ordinary request by itself gives no installer storage mode. An approved operation can change that mode for the entire UID before a particular install succeeds. Cancelling an individual installation does not constitute source revocation. |
| External paths | MediaProvider.isUidAllowedAccessToDataOrObbPathForFuse reaches the shared-package check and then the Android S+ mount check. FileUtils matches Android/obb and descendants case-insensitively. | Installer mode permits the special path check for other apps' expansion files. Other apps' Android/data fail this branch. The app retains access to its own directories. No conclusion about arbitrary files, private internal data or all actual kernel operations follows. |
| Revocation | StorageManagerService lines 4990–5000 kill the app when the operation leaves MODE_ALLOWED. Grant does not force this restart. | Recheck access after cold start and revocation. Reject shared UIDs for any future source-specific policy. |

## What GrapheneOS changes

In the pinned donor, [the parser](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java#L1112) consumes additional uses-permissions. [The hook selector](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/services/core/java/com/android/server/pm/ext/GmsCompatPkgParsingHooks.java) chooses by package name. [The Store hook](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java) adds REQUEST_INSTALL_PACKAGES, REQUEST_DELETE_PACKAGES and UPDATE_PACKAGES_WITHOUT_USER_ACTION. These are framework additions to parsed state. They leave publisher bytes unchanged but exceed our declaration-preserving scope. The selector alone cannot authenticate the publisher. The [upstream usage guide](https://grapheneos.org/usage#sandboxed-google-play) also describes automatic updates under specific conditions.

[Donor storage policy](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/services/core/java/com/android/server/StorageManagerService.java#L4589-L4606) requires ALLOW_ACCESS_TO_OBB_DIRECTORY as well as the source operation for an ordinary UID. This separates expansion-file access from installer trust. The frozen Lineage baseline lacks this additional control. Source approval would therefore carry a wider storage effect here. Keep approval off when unused.

## Reproduce offline

From the public checkout, supply a frozen Android 16 checkout and a review tree containing the pinned donor frameworks/base files.

```sh
python3 -IB scripts/play-merge/installer-storage/test.py "$FROZEN" "$REVIEW" \
    --catalog "$CATALOG" --tools "$TOOLS"
```

Both modes passed 144 host assertions. Omit both options for synthetic inputs alone. The optional [catalog check](play-installer-identity.md) verifies a historical snapshot and its seven APKs, then checks the base declarations again using AAPT2 on matching bytes. No APK code runs. The harness compiles extracted Java methods from SHA-256 pinned sources using the checkout JDK. It varies the two visibility declarations independently and compares frozen and donor mount decisions against the same frozen MediaProvider predicates. Service doubles supply a nonprivileged caller, UID membership, app-op state and potential donor flag. This isolates a storage-policy difference without simulating a complete GrapheneOS build.

The replay begins with normalized relative paths. It does not exercise real permissions, Settings transitions, FUSE, Zygote mount propagation, process death, installer dialogs or visibility results on a phone. Device status remains **Not tested**. No product policy changes.

A [separate host experiment](play-installer-obb.md) tests whether one verified installer UID can keep the ordinary storage mount throughout a trial. Its proposed restriction remains disabled.
