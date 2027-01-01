# Owner account advisory for the 1011 preview

This optional Android 16 library answers one narrow question. Does the visible Core package and authenticator metadata match the reviewed 1011 setup at the time of the check? It reads no accounts, never binds a service and grants no role. It adds only a package visibility query for Core. It does not check Store, the companion, framework eligibility or sign-in.

## Use one source set

Run the [exporter](../../scripts/play-merge/sdk-account-pair/sources.py) with an unused directory under private scratch. It uses only reviewed project sources. It needs no APKs or private build outputs.

```sh
python3 -IB scripts/play-merge/sdk-account-pair/sources.py "$PRIVATE/new-account-library"
```

Use the exported `src/main/java` in an ordinary Android library module with compile and minimum SDK 36, Java 17 and namespace `org.redmagicworkstation.accountcheck`. Merge its `src/main/AndroidManifest.xml`. This source set and the [historical library](play-sdk-account-check.md) define the same API and cannot share a classpath. An offline build script can also call `sources()` for the three Java texts and `manifest()` for the XML bytes.

Call `org.redmagicworkstation.accountcheck.AccountCheck.matchesReviewedSetup(context)` on a worker thread using the ordinary app's own unlocked Owner context. Show a generic unavailable state on false. A true result is informational only. Never cache it or use it to select or authorize an account flow.

## What matches

* The [pinned original](../../scripts/play-merge/sdk-account-check/sources.py) provides the public entry, UID and exact ordered certificate checks. The generator selects Core 264032035 from [services-identity](../../scripts/play-merge/services-identity/prepare.py), removes the unused Store branch and requires the base process for the nonexported authenticator. The previously tested [version-only change](play-sdk-process-coherence.md) accepted the stale process.
* The [install comparison](../../scripts/play-merge/sdk-account-pair/Install.java.in) uses the exact eleven split names from the reviewed 1011 English ARM64 plan. Android 16 `services/core/java/com/android/server/pm/parsing/PackageInfoUtils.java` lines 136 and 743–746 populate the split names and paths. The check compares the package and service application descriptions against one base location, including public paths and each matching sibling split. It never opens these paths. Other legitimate layouts or locales can return false.
* The check captures the initial path and installation timestamps as immutable values and repeats the installed-package check after each of two registration and service reads. It rejects a stopped, archived, disabled or unexpected package. The manifest target of the reviewed Core build is 37 even though this library uses SDK 36.

PackageManager and authenticator results may be filtered or cached. The SDK cannot guarantee a unique unfiltered UID, an atomic snapshot, file contents, replacement detection with identical metadata or the component chosen at a future bind. A real call could still fail. The library requires no account permission and never uses an account identifier.

## Generation boundaries

The framework [early path](../../scripts/play-merge/services-early/framework.py) already specializes the historical OwnerSnapshot for both 1011 versions and removes the old process. Old literals in receipt controls are negative cases. In contrast, [sdk-app](../../scripts/play-merge/sdk-app/apply_sdk.py) and [services-caller-peer](../../scripts/play-merge/services-caller-peer/test.py) retain the original [SdkIdentity](../../scripts/play-merge/sdk-identity/SdkIdentity.java.in). That role check still expects 263234035 and 85312740, applies lower config ceilings and denies even after successful metadata checks. These gates remain unchanged. The separate sender and installer identity experiments also have historical pins and are outside this library. Do not treat the advisory as evidence that the 1011 receiver or installation path works.

## Offline replay

Use an existing verified catalog and a private existing mode 0700 scratch directory.

```sh
python3 -IB scripts/play-merge/sdk-account-pair/test.py \
  "$FROZEN" "$STOCK_OUT" "$CATALOG" "$PRIVATE"
```

The replay checked the signed catalog, all twelve Core APKs and service process and XML declarations using the [coherence audit](../../scripts/play-merge/sdk-process-coherence/test.py). It built the exported sources against the public SDK 36 jar, compiled an independent caller against the finished jar and ran D8 and TraceReferences on both. The resulting test DEX SHA-256 was `2f36d6ae1b93bef167afb39ed6833662e613f26dd8f73a1ea4708fefa8e4089b`. The same caller and library class files ran on the host with synthetic service responses and the public signing lineage. Three expected matches and 64 denials passed, including stale service paths and a replacement during the second read. No APK code ran. Manifest merging, real service visibility, device execution and sign-in remain untested.
