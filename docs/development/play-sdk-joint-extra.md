# Disabled Play preview · remaining framework sources

Use the completed 169-file [joint build](../../scripts/play-merge/sdk-joint/) with its original frozen Lineage checkout and Soong output. The check pins the source tree, all nine stock counterparts and the legacy core system module. Keep the build outputs from the same trusted local run. The script does not authenticate the compiled jars or regenerate the main build.

```sh
mkdir -m 700 "$PRIVATE_PARENT/joint-extra"
python3 -B scripts/play-merge/sdk-joint-extra/run.py \
  "$FROZEN" "$OUT" "$JOINT_BUILD" "$PRIVATE_PARENT/joint-extra"
```

The six shipped files require the legacy core platform API surface. In particular, stock `AlarmManager` calls `ZoneInfoDb.hasTimeZone(String)`, which was missing with the main check’s core-all module. The legacy system module resolves this call without source edits or replacement ICU code.

Frozen JDK 21 compiled the stock files against stock framework jars, then the preview with joined framework classes first. Both builds produced 122 classes. Class names, non-private declarations and JVM descriptors matched. All six static initializer disassemblies matched after normalizing constant pool indices. The joined `GmsCompat` class has no static initializer or bytecode writes to the private enabled flag or current package ID. This leaves those fields at false and zero. These are host linkage checks only. Method bodies, permissions, annotations, ART behavior, module visibility and runtime resource overlays still require separate review.

## Runtime review of the pinned inputs

- **Restore stock telephony/common for the disabled build.** `LocationAccessPolicy.getLocationBypassPackages` (lines 397–400) unconditionally calls `android.util.PackageUtils.filterNonSystemPackages` (lines 256–281). This adds package lookups even with Play disabled and excludes missing, invisible or non-system entries from the resource allowlist. Frozen `core/res/res/values/config.xml` lists only `com.android.phone` here. Device overlays and caller-specific visibility could change the result. The test explicitly expects this difference on the original preview so a future reduction must be reviewed separately.
- In telephony/java, `SubscriptionManager` and `TelephonyManager` gate carrier mappings on package ID 7. Cell-info changes require compatibility enabled. The new security exception handlers rethrow when disabled.
- In apex/jobscheduler, `AlarmManager` gates exact alarm fallback, priority and work attribution changes on the enabled flag. In media, `MediaProjection` gates service calls and secure-display flag changes on Core ID 2. `AudioRecord` adds two private instance fields even while disabled. Its synthetic byte-array reads require the pseudo-track flag, set only inside the compatibility branch. Reassess every branch before enabling any role.

## Test-source coverage

The host compiles the changed `AppsFilterImplTest` calls and selected `PackageManagerSettingsTests` expressions against the joined server and framework classes. This includes the state constructor, setter and both state getter types. The random byte arrays in the copy test do not establish valid persisted scopes. All four Kotlin method exclusions in `AndroidPackageTest` resolve against joined `PackageImpl`. Full JUnit, Kotlin and instrumentation suites remain untested. No device, installation, signing or Android build is required for this replay.
