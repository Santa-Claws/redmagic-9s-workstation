# Core process selection on Android 16

**Keep 1009 as the historical Android 16 reference.** Replacing it with 1011 alone would leave two incompatible startup assumptions. Both rows remain blocked for release. The [service contract audit](play-services-contract.md) shows which Binder calls changed despite identical descriptors.

| Assumed system companion | Core | Store | Expected Core process | Android 16 QPR2 reference |
|---|---:|---:|---|---|
| 1009 | 263234035 | 85312740 | com.google.android.gms.persistent | Provider and process match the model |
| 1011 | 264032035 | 85354840 | com.google.android.gms | Missing RPC provider and wrong process assumption |

The [catalog verifier](../../scripts/play-merge/play-index.py) checked the pinned App Store key source and the December 21, 2026 signed catalog, then selected stable API 36 ARM64 variants. Both higher variants explicitly require system companion 1011 or later. The catalog provides **no system companion APK**. Its config holder 179 is a separate package. The two rows assume an available enabled system companion and model static dependencies only. No binary compatibility, installed state, dynamic dependency, current availability or login result follows from selection.

## What a matching framework needs

* Android 16 QPR2 [GmsHooks.java](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/GmsHooks.java#L79-L116) identifies the persistent process by a fixed suffix. [GmsCompatApp.java](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L54-L132) acquires Binder through RpcProvider and uses a distinct connectGmsCore call. The [1009 manifest](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/AndroidManifest.xml#L59-L65) exports that endpoint. The local disabled port omits active services and delivery.
* The upstream [transition](https://github.com/GrapheneOS/platform_frameworks_base/commit/c595e3dfa34d0cf4d612caad7e3e80cc71d2057f) moved the relevant persistent work. Android 17 QPR2 [GmsHooks.java](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L149-L153) uses the suffix below **263331000** and the package name at or above it. The newer process selector still accommodates older Core. [GmsCompatApp.java](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L31-L76) binds separate services and uses connect with a process Binder. The [1011 manifest](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/AndroidManifest.xml#L65-L75) protects GmsCompatService with an [internal CLIENT permission](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/AndroidManifest.xml#L22-L24). GmsClientCompatService is a separate client endpoint. Neither restores RpcProvider.
* A future 1011 test port must review the [system-side service process assignment](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/GmsCoreHooks.java#L116-L128), lifecycle, caller checks, permission enforcement and matching Binder interfaces together. Test process death and reconnect on an isolated build before any activation. Keep the service permission intact. No other companion version is inferred.

## Release boundary

Both selected pairs exceed config 179 row 1008. The [Android 16 installer](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4936-L4977) applies the limits by default to **Store-origin version changes** with an equal-version exception. Configured first-party distribution has a separate path. Ordinary installers are restricted. The donor startup predicate does not apply those limits. Our [release policy](../../scripts/play-merge/sdk-release-policy/) independently requires the caps and exact identities. The process threshold makes no release or installer decision and cannot be used to relax those gates.

## Offline reproduction

Use the [historical cache](play-config.md) containing build.gradle.kts and metadata.1.0.sjson.

```sh
python3 -IB scripts/play-merge/process-generation/test.py "$CATALOG"
python3 -IB scripts/play-merge/process-generation/audit.py "$CATALOG"
```

Five test groups cover signed selection, corrupted inputs, both sides of the exact threshold, crossed transports and invalid values. For optional source checks append `--sources "$SOURCES"` to audit.py. Place the linked GmsHooks.java, GmsCompatApp.java and AndroidManifest.xml unmodified in each of `1009/` and `1011/` beneath that directory, pairing 1009 with Android 16 and 1011 with Android 17. Both upstream triplets passed the SHA-256 and source checks during review. The default run models those predicates in Python. It neither executes upstream code nor observes an Android process.

[Two signed package sets](play-services-identity.md) now exercise the process selection against Android 16 parser and server snapshots.
