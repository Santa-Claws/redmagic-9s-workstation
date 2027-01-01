# Android 16 lifecycle compile for GmsCompat 1011

The isolated adaptation resolves the nine lifecycle errors in [the previous compile](play-services-compile.md). It also exposes **12 compilation failures in three older callers**. The joint7 startup gate remains disabled. No Android process, worker thread or service runs during this test.

Use the same pinned inputs and populated private caches as the previous compile. From the repository root run

```sh
python3 -B scripts/play-merge/services-lifecycle/test.py "$HOME/redmagic-workstation/.build-local/owner-lab"
```

The [test](../../scripts/play-merge/services-lifecycle/test.py) first replays the old positive and negative controls unchanged. In temporary storage it combines joint7’s real Android 16 `GmsHooks` with declarations and statements from upstream [1011 initialization and process selection](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L94-L153) and [handler access](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsHooks.java#L771-L775). The merged source hash is pinned. The Kotlin and AIDL outputs from the first stage are reused. Java compilation now includes the adapted hooks, bridge, both receiver paths, synchronous binding, companion helpers and both service entries together.

## What the ordering establishes

* The dedicated thread starts before process selection or registration. Frozen Android 16 `HandlerThread.getThreadHandler()` uses `getLooper()`, which can return null before start and otherwise waits for initialization. A main-thread substitute would change this contract.
* Only the existing Core branch selects its main process. Below version code 263331000 the selector returns `com.google.android.gms.persistent`. At and above it the result is `com.google.android.gms`. Code inspection and disassembly check the exact cutoff and branch direction. This selector assumes a validated application identity and version. It cannot establish either.
* The hook connects under the existing configuration lock before initializing main-process flag overrides. The upstream [connection](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L59-L77) sets up privileged settings and config listeners before the initial Binder call, making lock order and receiver authorization important. No receiver is installed here.
* Four source mutations remove startup, move the inclusive threshold, substitute the main handler or remove the Core branch guard. Each must fail. The compiled ordering check uses the pinned JDK’s disassembler and never executes the generated classes.

Upstream expects one initialization per process and a [permanent main binding](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/util/SynchronousServiceBinding.java#L62-L69). The hook has no matching thread shutdown or second-start guard. An in-process restart could leave a thread or receivers behind. No teardown, failure recovery, race freedom or Binder authorization has been demonstrated.

## Why this cannot ship

The test preserves the legacy `.persistent` field for older consumers. Inside the adapted hooks the main-process flag now selects flag initialization and phenotype database tracking. Outside that file, legacy `GmcPackageManager` and `BinderGca2Gms` still consult the old field. No forced component changes, exception handler, process elevation or library initialization are added by the adaptation.

The same unmodified `GmcBinderDefs`, `GmcMediaProjectionService` and `PlayStoreHooks` compile with the 1009 transport. Against the new bridge they lose five direct getter calls, five failure-handler calls, a permission constant and one direct client Binder method. The new client getter returns a binding wrapper. This is a targeted lower bound on incompatible consumers. The [consumer replay](play-services-consumers.md) tracks lifetime, failure handling and sender requirements across those callers. It blocks the two protected session branches while a compatible policy refresh is missing. Reintroducing a raw Binder getter or aliasing the old permission would leave those obligations unresolved.
