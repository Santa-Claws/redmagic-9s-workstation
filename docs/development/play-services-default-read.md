# Android 16 private settings read trial

**Keep private reads disabled.** The reviewed startup path provides no production key allowlist. The eight v179 sections contain flags and other compatibility rules. None defines a list of private settings defaults. [Connection setup](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L59-L78) initializes observer state and [registers a receiver](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmcPrivSettingsHooks.java#L31-L45). It does not require an initial private value. We cannot infer what proprietary app code requests later.

In the pinned Android 16 overlay, the two explicit settings reads in the compatibility hooks stay on the ordinary Android path. `GmsHooks.java:162–163` names a known Secure field, ANDROID_ID. `PlayStoreHooks.java:419` uses the reserved Global key prefix `gmscompat`. The trial checks dispatch only and never reads either value.

## Owner boundary

In `frameworks/base/core/java/android/provider/Settings.java:3737–3748`, the private route precedes the stock `isSelf` calculation used for caching. Only namespace and key reach [the companion getter](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L416-L418). A synthetic user 10 request for an unknown Secure setting reaches the same local read as user 0. This shows loss of request scope. No cross-user disclosure was demonstrated.

A future Owner-only implementation must validate both the caller and the requested user **before** forwarding any private read. Keep stock requests on their existing Android path. The test guard rejects nonzero and special user IDs for private reads. It models only the requested user check. DeviceConfig has no requested user in this hook and requires separate review. Keep observer delivery, writes and unreviewed namespaces closed.

## Offline replay

Use the existing pinned source tree, generated 1011 AIDL build and Android host dependencies. Supply a private scratch directory outside the project.

```sh
mkdir -m 700 "$work/services-default-read"
python3 -IB scripts/play-merge/services-default-read/test.py \
  "$lab" "$tree" "$no_location" "$work/services-default-read"
```

Five Android 16 Robolectric tests passed. [The runner](../../scripts/play-merge/services-default-read/test.py) compiles the pinned Kotlin [storage and getter](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/PrivSettings.kt#L11-L32) and extracts the Java routing branches. The fixture selects the branch locally, uses Android 16 host field tables, replaces the stock continuation with a marker and calls the getter in memory. A synthetic preferences object accepts only a single key in three namespaces. Five missing reads open three namespaces. Unexpected values, other keys and unreviewed namespaces fail closed.

The [restricted request check](../../scripts/play-merge/services-sdk/Request.java) accepts the main config transaction shape at `FIRST_CALL_TRANSACTION + 13` and rejects private get and both puts at offsets 14–16 for both roles. No Binder endpoint, real preferences, broadcasts, production gate change or on-device test is involved.
