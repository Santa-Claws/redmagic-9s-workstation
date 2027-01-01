# Selecting a sandboxed Play configuration for Owner

**Keep the [release guard](play-update-policy.md) closed.** Config 179 is an authenticated candidate for offline testing. No eligible Core and Store pair meets the current local ceilings.

## What the channels offer

The [production catalog](https://apps.grapheneos.org/metadata.1.0.sjson) still returned the [December 21 signed snapshot](play-config.md) on recheck with the [offline verifier](../../scripts/play-merge/play-index.py). Treat this as a dated observation. The [App Store supports multiple channels](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/Repo.kt#L130-L140), but every listed Core, Store and GmsCompatConfig variant is stable.

For API 36 ARM64, assuming an enabled system companion 1009 yields Core 263234035 and Store 85312740. Companion 1011 yields 264032035 and 85354840. Older ARM Core 244034029 ends at API 34, leaving Store 84251530 without a suitable under-limit partner. The [dependency parser](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/Repo.kt#L299) uses Core's holder dependency. Embedded data cannot satisfy that package check. Holder 179 itself requires API 32 and enabled system companion 1000 or newer.

## What changed in 179

I verified the 24,755-byte holder against the signed catalog hash, [pinned signer](../../scripts/play/stage.py), package name and version. It contained no DEX or native libraries. Its single configuration matched [config-179 source](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config#L332-L339) byte for byte. Payload SHA-256 is `696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd`.

Across config-170 through config-179 the parser and version map stayed identical. Both companions select row 1008, limiting Core to 245099999 and Store to 84459999. Yet 175 onward includes a [WebAuthn workaround explicitly targeting 263234035](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config#L125-L128).

The [Android 16 QPR2 installer](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4936-L4977) applies those limits to Store-origin sessions by default. [GrapheneOS App Store delivery](https://grapheneos.org/usage#sandboxed-google-play) follows a separate path. [Android 17 QPR2](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/PackageInstallerSession.java#L5190-L5239) instead restricts default Store-origin updates to same-version splits. Our universal ceiling is deliberately stricter. Neither the workaround nor the catalog proves compatibility on Lineage.

## Separate installer gate

The [16](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L11-L22) and [17](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L11-L22) framework parsers add install requests, delete requests and unattended updates. Signing the companion cannot supply Store's missing declaration. Keep these hooks off. Require a vendor declaration or separately reviewed identity-bound request path, retaining [Android consent tests](play-installer-request.md).

## Offline reproduction

Use the [host test](../../scripts/play-merge/config-candidate/run.sh) with the same API 36 output and framework classes as [the original parser harness](../../scripts/play-merge/parser.sh). Supply the disabled overlay tree, a catalog directory containing the pinned `build.gradle.kts` and `metadata.1.0.sjson` from the [catalog audit](play-config.md), and a private writable cache containing [base.apk](https://apps.grapheneos.org/packages/app.grapheneos.gmscompat.config/179/base.apk) and [gmscompat_config](https://raw.githubusercontent.com/GrapheneOS/platform_packages_apps_GmsCompat/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config). The test reads local inputs only and removes its temporary classes.

```sh
scripts/play-merge/config-candidate/run.sh "$FROZEN" "$OUT" "$OVERLAY_TREE" \
    "$COMPILED_CLASSES" "$CATALOG" "$CACHE"
```

On 2027-01-01, the unchanged 1009 parser accepted 170 through its embedded entry point and rejected 179 plus five invalid asset cases. Host reflection exercised the private parsing stage independently on both files. Both passed using the API 36 public method name projection. Four malformed controls failed as expected, covering missing method, unknown permission, bad flag action and invalid component mode. A separate corruption check rejected a one-byte change to either APK or source. These tests cannot verify runtime signatures of stubbed methods, actual Binder responses or Android behavior.

179 adds six false flags, disables GestureExchangeService and emulates Core’s self-check for ACCESS_MEDIA_LOCATION. This does not grant media access. Broker permissions remain unchanged. The four added method stubs cover getRoleHolders, queryEvents, HookedLocationManager.getLastKnownLocation and injectSmsPdu, bringing the total to 109 methods in 37 classes. Review these changes before considering deployment. The holder targets API 37 with minimum 32. Compatibility on this ROM remains untested.

Before considering any exception, test a separately authorized updater on a disposable build. Pin the ROM, actual companion, holder, Google signers and every split hash together. Reject expired or rolled-back metadata and tuple drift. Preserve Store-origin restrictions and reject version spoofing, arbitrary archives and downgrades.

The [Android 16 holder check](../../scripts/play-merge/sdk-holder/) verified the archived publisher and configuration twice on the device. The phone never installed the holder or activated a rule.

An [SDK-only diagnostic port of the parser](../../scripts/play-merge/sdk-holder-parser/) subsequently read the same pinned input on Android 16. Two trials each passed six malformed controls, using a host-reviewed name list for hidden API checks. The unchanged embedded entry still expects 170 and no rule is active.
