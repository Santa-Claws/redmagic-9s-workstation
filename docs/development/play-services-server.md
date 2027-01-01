# Android 16 server process selection for Core

The [server replay](../../scripts/play-merge/services-server/test.py) removes the fixed persistent-process constant from a disposable copy of the [caller build](play-services-callers.md). The server compiles with a private process prediction. Its `addServices` returns null, exactly like the default hook. The server never calls the prediction. No service, permission, exported component, exemption or process binding is added.

## Reproduce offline

Use the caller caches and the [two signed cluster fixtures](play-services-identity.md). The harness expects `joint7/overlay/tree` and `android16-host/input` under `$LAB/companion-lab`, the four version directories under `$LAB/play-catalog` and frozen Soong output under `$LAB/../sources/lineage-23.2/out`. Keep the [upstream server source](https://raw.githubusercontent.com/GrapheneOS/platform_frameworks_base/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/GmsCoreHooks.java) at `$LAB/companion-lab/services-server/cache/GmsCoreHooks.java` inside private mode 0700 scratch. Expected SHA-256 is `8d2db3d4795b1f10ec5a6c64364fb760769aaa995b4da5e8c5c62e08314b92d5`.

```sh
LAB="$HOME/redmagic-workstation/.build-local/owner-lab"
python3 -IB scripts/play-merge/services-server/test.py "$LAB"
```

Two negative compilations reproduce the obsolete constant and the missing `ParsingPackage.getLongVersionCode()`. Android 16's concrete `PackageImpl` also implements `AndroidPackage` and composes the long version from the two manifest fields. The private prediction requires that interface, the Core name and a positive version. It delegates to the [1011 selector](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L149-L153). The replay checks the null service return in bytecode and the default registry in source.

The [host extension](../../scripts/play-merge/services-server/signed.py) runs the two pinned method bodies against real Android 16 parser output with a local package-name constant. It reuses the signed catalog and split checks, synthetic UIDs, package settings and bind tests. Neither APK code nor the modified system server runs. Each edition passed ten tests, including one new projection test.

| Core version | Predicted process | Actual Cast provider process |
| --- | --- | --- |
| 263234035 | `com.google.android.gms.persistent` | `com.google.android.gms.persistent` |
| 264032035 | `com.google.android.gms` | `com.google.android.gms` |

Each cluster declared one media-projection foreground service, `CastRemoteDisplayProviderService_Persistent`. Despite its suffix it moves to the main process at the newer version. It is exported under signature permission `BIND_REMOTE_DISPLAY`. Both clusters request the general and media-projection foreground service permissions. These declarations establish neither running service state nor user consent. Both request `FOREGROUND_SERVICE_SYSTEM_EXEMPTED` and neither requests `FOREGROUND_SERVICE_SPECIAL_USE`. Keep the donor's inherited substitution disabled.

## Why service activation remains blocked

* `ParsingPackageUtils.java:2484` asks for extra services before reliable installed UID and signer state are available. Both Core manifests declare a shared UID they are leaving. Fresh modeled installs have no shared user. Retaining the shared UID leaves the process prediction unchanged and fails the installed identity check. Future authorization requires current unfiltered UID membership, package, signer, version, process and user checks.
* [Upstream server hooks](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/GmsCoreHooks.java#L103-L133) add permission requests, a private projection helper, a direct-boot persistent service protected by the companion permission and an exported direct-boot file proxy. [Upstream startup](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L128-L144) requests a persistent foreground binding to protect notification delivery from freezing. This preview imports none of those behaviors. Background delivery remains unverified.
* Joint7 `MediaProjection.java:90` calls the helper for Core without checking process equality. [The helper](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmcMediaProjectionService.java#L20-L68) waits indefinitely on a process-local latch. A service in another process cannot signal that latch. Failure before notification or foreground startup can also leave a waiter blocked. Keep both client and server paths disabled together.
* Frozen `ForegroundServiceTypePolicy.java:427` checks the type permission and capture permission or projection app-op. `MediaProjectionManagerService.java:1227,1503` checks a running media-projection service by UID for ordinary modern apps and contains a flag-controlled caller check. Preserve these checks and ordinary projection consent. Test the stock Cast path first on a disposable system. Verify which process actually calls projection, permission denials, cancellation, process death and foreground teardown before considering any helper. The manifest alone cannot establish a need for one.
