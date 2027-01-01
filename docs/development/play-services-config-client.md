# Android 16 Core startup flag preview

[StartupFlags](../../scripts/play-merge/services-config-client/StartupFlags.java) computes an immutable in-memory view of the reviewed v179 Gservices and Phenotype flags. It calls only public Android SDK methods. It registers nothing, sends nothing and writes no settings. The client remains disconnected from Android startup. No service, privilege or release decision changes.

## Where this fits

In the proposed Core main-process [review listener](play-services-session.md), the comparison point is `StartupFlags.preview(context, process, status, caps)` after cleanup. Discard the result. A rejected status, unavailable values, unsupported process, unexpected permission result or changed grant sample must terminate the comparison. Never reuse a previous result. The test injects this call into the temporary listener only.

* The process argument and context must come from the checked [local caller](play-services-owner.md). The supported 1011 branch uses `com.google.android.gms` beginning at version 263331000. Store and older persistent processes are out of scope. A matching name, result enum or dictionary word cannot authenticate a caller. The service still needs its own [transaction checks](play-services-caller-peer.md).
* This preview assumes the grants returned by `checkSelfPermission` describe the actual caller. A separate companion would sample its own UID. Even two equal samples cannot rule out changes in between. The framework comparison uses an empty permission exception cache and fails if a direct package-manager check would be needed. Do not use this path under permission spoofing.
* The fixed dictionary covers two string values and 33 Boolean flags. One flag applies without coarse location permission and two apply without Contacts permission. Empty namespaces are preserved. A recomputation cannot establish that a receiver clears old values. This is a comparison of outgoing data only.

## Full startup dependencies

Upstream 1011 [GmsHooks.init](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L94-L146) initializes its thread and library, obtains a configuration under the update lock, then initializes flag overrides in the Core main process. The [connection](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L59-L78) sets up settings observers and config replacement handling before returning the initial configuration. The [companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L48-L82) links process death, rechecks the holder version, handles a stale parse and awaits its foreground service. The one-shot SDK exchange cannot supply this lifetime or the complete configuration with stubs, permission caches and policy. Never publish this reduced view via GmsHooks. The v179 ceilings and release blocks remain as described in [process generation](play-process-generation.md).

Upstream [settings storage](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/PrivSettings.kt) uses private device-protected preferences per namespace for a subset of Global, Secure and DeviceConfig operations. It requires no writes to system settings. The [framework observer](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmcPrivSettingsHooks.java#L31-L55) uses an exported permission-protected receiver, a background handler and hidden framework types elsewhere in the interface. A safe follow-up would isolate the private value store behind a fixed namespace and key allowlist and test read defaults before any IPC. Leave both directions of observer delivery disabled until sender and recipient authentication, user isolation and teardown are established.

## Offline replay

Use the existing frozen checkout, [review session](play-services-session.md) generated source root, [joined framework](play-services-bundle.md) build root and Android host dependency cache. Use an empty private directory outside the checkout for scratch.

```sh
TMPDIR="$scratch" python3 -IB scripts/play-merge/services-config-client/test.py \
  "$frozen" "$work/protocol-trial/work" "$joined" "$session_src" \
  "$work/android16-host/input" "$scratch"
```

The seven client sources passed SDK 36 compilation, D8 and TraceReferences. The combined DEX SHA-256 was `8d0f9f4d8ec0bf2e824cef421e5862637d3ef3c698d430ba35a462d173c35870`. The test reuses pinned generated inputs and does not refresh the catalogue, inspect installed packages or access a device.

Twelve Android 16 host tests passed. Nine exercise the existing session callbacks with synthetic Binder responses, including a successful Store read that the preview rejects. Three exercise the consumer and negative controls. The real joined GmsFlagOverrides registration and replay logic runs against a sink without a backing context. Initial delivery, first Phenotype commit and three unlock events yielded 33, 32, 31, 30 and 33 Boolean entries. A duplicate commit produced no events. The harness checks exact keys, values, type strings, target package and namespace membership.

The original joined consumers hit `NoSuchMethodError` on the stock Android 16 host because they log extras via `Bundle.toStringDeep()`, a joined framework addition. The harness recompiles the two pinned consumer sources omitting just those logging statements. It uses the [prior projection](play-sdk-projection.md), substitutes local configuration and context accessors, and extracts the actual joined permission method. These results concern the joined Android 16 implementation. The tests do not establish full upstream compatibility, receiver acceptance, login or notification delivery.

The missing method is **specific to the stock host test**. In the [156-file source overlay](play-services-source.md) with inventory SHA-256 `638aae0333a8d04dfdf6bfe2303ab5ee6be0e566ab85c78b973152fc6b0f6dc7`, `frameworks/base/core/java/android/os/Bundle.java:1594` defines the public instance method called by `com/android/internal/gmscompat/flags/GservicesFlags.java:30` and `PhenotypeFlags.java:50` under that same Java root. The preceding stock-location compile's `android/os/Bundle.class` declares `public java.lang.String toStringDeep()` and `GservicesFlags.class` invokes exactly that descriptor. The overlay supplies the method. Removing the temporary harness workaround would still break the stock host test, which loads the unmodified Android 16 host archive. Logging payloads on a real system remains a separate privacy concern.
