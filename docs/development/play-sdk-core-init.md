# Core provider selection before Android binds the application

**An unlocked Owner launch hits a potential blocker inside system_server.** Given the default manifest state and an ordinary UID denied `INTERACT_ACROSS_USERS`, the extracted Android 16 methods select Core's singleton router and throw during the singleton check. Both stock and the [disabled preview](play-services-platform.md) give this result. This is a conditional source result. A full package scan and process launch remain untested.

The signed English ARM64 clusters both declare `com.google.android.gms.chimera.container.router.SingletonComponentRouterProvider` in the base APK, enabled, unexported and single-user. Neither declaration opts into direct boot. Its authority is `com.google.android.chimera.router.singleton`. The [upstream process selector](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L149-L153) agrees with the resolved APK resource in both cases.

| Companion assumption | Signed Core | Router process |
| --- | ---: | --- |
| 1009 | 263234035 | com.google.android.gms.persistent |
| 1011 | 264032035 | com.google.android.gms |

The 1011 selector comes from the Android 17 QPR2 donor. We are evaluating an Android 16 adaptation. The process merge puts the issue on the default process path in the second row. Other processes need separate evaluation.

## Why app-side startup comes too late

Android reserves [cross-user singletons](https://source.android.com/docs/devices/admin/multiuser-apps) for system apps. [Provider export and URI access](https://developer.android.com/guide/topics/manifest/provider-element) are separate checks. This port aims to keep Play services an ordinary app scoped to its own user.

Paths below are relative to `frameworks/base` in the frozen Android 16 checkout.

1. `core/java/com/android/internal/pm/pkg/component/ParsedProviderUtils.java` lines 130–131 read the single-user bit. `services/core/java/com/android/server/pm/ScanPackageUtils.java` line 947 invokes the nonprivileged export restriction. `core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java` lines 3120–3126 set exported to false and leave the bit intact. `pm/parsing/PackageInfoUtils.java` line 698 copies the flags.
2. Under `services/core/java/com/android/server`, `am/ActivityManagerService.java` lines 4704–4707 generate providers during normal attach, before `thread.bindApplication` at 4834. `pm/ComputerEngine.java` lines 2800–2816 and 4911–4950 select providers matching the process and user state. The unlocked user matches direct-boot-unaware components. The locked selection omits this provider. Unlock can trigger another provider pass.
3. `am/ContentProviderHelper.java` lines 1272–1274 call `isSingleton` before checking the user. Owner 0 still faces this check. Stock `ActivityManagerService.java` lines 13951–13968 require a real UID permission for the single-user flag. The APK requests that permission. Android defines it as `signature|privileged|development|role` in `core/res/AndroidManifest.xml` lines 3470–3471.
4. In the preview, AMS line 13962 contains an additional branch that would classify a compatibility-enabled component as local to its user. The preview's `core/java/android/app/compat/gms/GmsCompat.java` lines 110–117 return false, leaving the denial intact. Its `maybeEnable` is inert. App-side [library initialization, config connection, flag setup and component settings](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L94-L146) all depend on reaching the app bind path.

## Reproduce offline

Use the verified preview tree and the exact [1011 compile cache](play-services-compile.md) copy of GmsHooks.java. The [receiver verifier](play-sdk-core-flags.md) supplies the signed historical catalog, cluster, signer lineage and resource checks. No holder, APK execution, network, installation, grant or device is involved.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-core-init/test.py \
  "$FROZEN" "$STOCK_OUT" "$CATALOG" "$SERVICES_PLATFORM_RUN/tree" \
  "$SERVICES_COMPILE_CACHE/GmsHooks.java"
```

The [test](../../scripts/play-merge/sdk-core-init/test.py) verified 24 APKs, rejected four wrong-process or duplicate declaration controls and replayed 32 selection cases, four ordinary non-singleton controls and four expected denials. It compiles the actual process selector, flag expansion, availability, component match, enablement, both singleton methods and disabled compatibility predicates. The [fixture](../../scripts/play-merge/sdk-core-init/Check.java.in) supplies a synthetic UID, user and package state, a denying permission service and inert logging. It checks the source ordering separately. No case grants cross-user access.

The next isolated platform check should examine the real resolved ProviderInfo and selected list after package scanning, including component overrides, user unlock, authority registration and package visibility. Confirm the effective bit and the denied UID permission before drawing a launch conclusion. Keep all cross-user permissions denied and the broad compatibility switch closed. Any future per-user component design needs independent checks for provider acquisition, registration, lookup and cross-user isolation as well as startup. The current result cannot authorize release, sign-in or Store installation.
