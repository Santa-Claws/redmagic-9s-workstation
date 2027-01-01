# Android 16 compatibility decision for Core

The [ARM64 package guest](play-services-arm-pm.md) normally runs `ScanPackageUtils.applyPolicy` without a running platform compatibility service. Does the target-SDK fallback change the test-library decision? **For signed Core 264032035 and the stock declarations, the two decisions agree.** The [compatibility replay](../../scripts/play-merge/services-boot-art/pm-compat/) evaluates the real local decision on ARM64 ART and observes the unchanged stock fallback in the same scan.

## Replay

Use the same offline inputs, tooling and private storage as the package guest. The additional input comes from `target/product/tiro/system/etc/compatconfig/services-platform-compat-config.xml` in the matching build output.

```sh
scratch=$(mktemp -d)
python3 -IB scripts/play-merge/services-boot-art/pm-compat/test.py \
    "$frozen" "$stock_out" "$catalog" "$scratch"
```

The launcher pins the build XML, reviewed Android sources, probe DEX and PM replay. It embeds the exact XML as data in a private temporary Java source. No platform source, system image, policy or service registration changes. The guest uses the package replay's networkless, volatile machine. Keep the generated files and logs private.

## Observations

* The Android services XML parser read 117 unique declarations. `CompatConfig` resolved `REMOVE_ANDROID_TEST_BASE` to 133396946 with a threshold of 30. The test rejects missing declarations because unknown IDs default to enabled.
* Android's `AndroidPackageUtils.generateAppInfoWithoutState` produced a target SDK of 37 for the verified Core package. `CompatConfig.getCompatChange` and `isChangeEnabled` returned enabled. Copies of that `ApplicationInfo` set to 29 and 30 returned disabled and enabled respectively. An independent threshold-37 declaration, 378605160, stayed disabled for the original app because `CompatChange.isEnabled` caps the target at platform SDK 36.
* `AndroidTestBaseUpdater` falls back to target SDK above 29. Its enabled branch adds `android.test.base` implicitly only when `android.test.runner` is present. Neither appears in Core's required or optional libraries before or after policy. The stock singleton provider and Parcel checks passed. Four missing-stage and two duplicate-stage trace controls were rejected offline.

## Scope

The probe uses the same local lookup and decision calls as `PlatformCompat.isChangeEnabledAndReportInternal` in `frameworks/base/services/core/java/com/android/server/compat/PlatformCompat.java`. The stock `XmlParser`, `CompatChange` and `CompatConfig.addChange` load the pinned declarations in memory. The evaluator uses `AndroidBuildClassifier` from the guest and a null context for the configuration constructor. No overrides, persistent device state, package receiver or reporting are active. Only this services XML is loaded.

The Binder lookup inside `AndroidTestBaseUpdater` still receives an unavailable service, which the baseline requires. The probe computes the independent answer immediately before the scan. It does not inject the answer, publish a service, or grant `LOG_COMPAT_CHANGE` or `READ_COMPAT_CHANGE_CONFIG`. Testing that permissioned endpoint, live overrides and installation behavior requires a fuller Android environment. This result applies to the one library decision only.
