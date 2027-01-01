# GmsCompat 1011 service compilation on Android 16

**The two Java services and both Kotlin Binder implementations compile in this host diagnostic. The companion and framework do not yet build together.** A successful run requires the known integration failures to reproduce. Nothing is registered, signed, installed or run on Android.

## Offline replay

Use the frozen Android 16 workspace with its matching stock Soong output, the disabled joint7 classes and companion jar, and the [service contract](play-services-contract.md) source cache in `companion-lab/services-input`. Run from the repository root with Python 3.11 or later.

```sh
python3 -B scripts/play-merge/services-compile/check.py "$HOME/redmagic-workstation/.build-local/owner-lab"
```

The additional 15 [pinned inputs](../../scripts/play-merge/services-compile/pins.sha256) live under `companion-lab/services-compile/cache`. Only when provisioning an empty cache, append `--fetch` to retrieve the source and resources from the fixed GrapheneOS [companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/ec7666502af6011bc3ed0356fa34746bde8e230e) and [framework](https://github.com/GrapheneOS/platform_frameworks_base/tree/aac75494497cf4ab8b52615d167ccb4d847b9e14) commits. That invocation only fills the cache. Replay separately without the flag. These are source and local artifact hashes, with no claim about an APK signer. A rebuilt jar or changed joint tree requires independent review.

## What the compiler established

* The contract check regenerates the AIDL classes. The diagnostic removes the previous Binder interfaces, implementations and replaced companion classes from the supplemental classpath.
* Without the Android platform jars, the Kotlin implementations fail even with the remaining joint dependencies. The client uses hidden `userId` and `getCredentialProviderServices`. The main Binder needs `StringParceledListSlice`.
* With framework and ConfigInfrastructure classes, frozen Kotlin emits both Binders plus Notifications and PrivSettings. The compiler resolves Java source declarations for 1011 helpers. This step does **not** compile those Java bodies. AAPT2 only merges resource symbols, using a root manifest element with no components. A full resource link still needs the theme dependencies for `colorControlNormal`.
* Java 17 with annotation processing disabled compiles both service entries against just those emitted classes, regenerated AIDL and SDK 36. [SynchronousServiceBinding](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/util/SynchronousServiceBinding.java) compiles independently with the Android 16 platform dependencies.

## What still blocks integration

1. [ConfigUpdateReceiver](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/ConfigUpdateReceiver.java#L36-L37) against joint7 gives two errors. The old framework lacks `CONFIG_UPDATED_BROADCAST` and `CLIENT_PERMISSION`.
2. Including the actual 1011 [GmsCompatApp](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java), synchronous binding, config listener and privileged settings hook reduces the unresolved symbols in this slice to two lifecycle dependencies. Four errors reference `GmsHooks.inMainGmsCoreProcess` and five reference `GmsHooks.getBackgroundHandler()`. The upstream [initialization](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L94-L107) starts a thread and determines the main process from Core identity, version and process name. Its [handler](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L771-L779) depends on that initialization. This source is inspected only.

The next step is to review initialization order and process selection together before any binding experiment. A constant flag or arbitrary handler would hide real lifecycle obligations. This limited compile uses remaining adapted 1009 helpers and cannot establish runtime linkage, sender authentication, permission enforcement, package eligibility or safe execution of the privileged operations referenced by upstream.

The [lifecycle replay](play-services-lifecycle.md) adds the two missing hooks in isolation and tests which older consumers still need migration.
