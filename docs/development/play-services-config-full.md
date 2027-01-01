# Android 16 client verification of the complete configuration

[TypedReview](../../scripts/play-merge/services-config-full/TypedReview.java) adds a second, local read to the [one-shot session](play-services-session.md) in a private test build. It runs off the main thread in the Core and Store main-process fixtures, after both replies agree and before the last identity and liveness checks. The caller verifies the installed data package independently using the pinning rules from the [delivery trial](play-services-delivery.md). No new Binder operation is required.

The comparison covers the revision, both version limits, every namespace, flag value, action, permission condition, default pattern and component rule in the wire projection. The local parser constructs the remaining fields from signed data only. The comparison returns counts and discards the model. No component state changes, permission decisions, stub calls, private settings reads or hook activation follow. A missing package or a late result cannot revive a canceled session. The narrower [startup preview](play-services-config-client.md) remains a separate test.

## Evidence

* Five parser tests compare the typed result against the unmodified companion parser, including parcel round trips, malformed rules and mutations. Revision 179 produced 21 namespaces, 33 Phenotype flags, two Gservices flags, one default pattern, six component rules, 37 stub classes with 109 methods, 11 self checks and one broker permission set. The host supplies version and release-mode fixtures and keeps compatibility disabled.
* Five installed-package tests use simulated PackageManager records and the real pinned v179 APK as data outside the classpath. The Android 16 signature verifier uses its file read path on the host. A one-byte change fails validation. The test supplies the platform signing entry point and selects the file read path so the host JVM can run the verifier.
* Eleven session tests exercise both main processes with simulated identities, including cancellation during the local read, a missing local holder, endpoint death, timeout and changed identity. All 21 tests passed. These tests do not prove Android will expose the holder to either real caller.
* Nine Java sources compiled against SDK 36 and eight pinned framework model classes. D8 and TraceReferences passed. The resulting DEX SHA-256 was `91928fed7720ecb8cb18864153987abcb3f41018b0035a5b89c2b782539b5b92`. The model classes belong on the framework side. This DEX is a test output only.

## Replay

Use the frozen Android source and SDK system image, the 1011 [joined build](play-services-bundle.md) directory containing `classes`, the session's staged `src`, the 1011 companion source, the delivery input directory, a verified v179 directory containing `base.apk`, the offline Android 16 test dependencies and an empty private scratch directory.

```sh
umask 077
python3 -IBu scripts/play-merge/services-config-full/test.py \
    "$FROZEN" "$SDK_SYSTEM" "$JOINED" "$SESSION_SRC" "$COMPANION_1011" \
    "$DELIVERY" "$CACHE" "$OFFLINE_DEPS" "$PRIVATE_SCRATCH"
```

The tests leave the ROM and companion unchanged. The actual startup path, signing and version policy, package visibility, service lifetime and consent still require separate integration and device checks.
