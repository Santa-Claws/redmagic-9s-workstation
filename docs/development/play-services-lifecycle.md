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

## Closing a disabled SDK receiver

[receiver.py](../../scripts/play-merge/services-lifecycle/receiver.py) is a separate host-only change to the [disabled SDK service](play-services-sdk.md). It leaves both app hooks and both manifest entries off. It has no effect on the earlier framework compile.

The upstream [GmsCompatApp.connect](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java) uses a permanent binding and creates a process token. [BinderGms2Gca.kt lines 49–100](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L49-L100) requests a persistent foreground service, stores the token, registers a death callback and releases the service on death. None of those facilities are needed for the reduced, synchronous SDK read.

The [one-shot client](play-services-session.md) already unbinds. The original SDK receiver had no corresponding end of life. A retained handle could still read after unbind and destruction **under the simulated eligible role**. The real role gate rejects callers throughout. No unauthorized access on a device has been demonstrated.

The derivative allows one outstanding receiver. Main-thread unbind and destruction clear its volatile application context without waiting for a Binder worker. Each published receiver closes permanently. A worker checks for closure before authorization, around snapshot verification and before returning a value. Connect checks caller-supplied token liveness before and after the read. The token is never a credential and the receiver neither retains it nor registers callbacks. A descriptor inquiry can still return public interface metadata.

Returning false from `onUnbind` does **not** promise a fresh endpoint. In frozen Android 16, `ActivityThread.java:5610–5619` only requests a rebind notification on true. `ActiveServices.java:4453–4480` can hand a new client the cached Binder of a running service. That handle stays closed, even if a new client receives it. A genuinely new `onBind` can supply a new receiver. An overlapping second bind request can fail closed. There is no attempt to restart a service to recover availability.

### Offline receiver replay

Use a retained output directory of [services-sdk/build.py](../../scripts/play-merge/services-sdk/build.py) after `make` and `inspect`. The standalone SDK CLI removes its temporary outputs on exit. The receiver check needs only the two generated source directories `caller/` and `receiver/`, plus `tree.txt`. Use private Android 16 host dependencies and the same public SDK Java base as that build.

```sh
umask 077
mkdir -p -m 700 "$SCRATCH"
python3 -IBu scripts/play-merge/services-lifecycle/receiver_test.py \
  "$FROZEN" "$JOINT/work/sdk-java-base/system" "$SDK_BUILD" "$HOST_DEPS" "$SCRATCH"
```

The pinned `adapt(raw)` takes the original Java bytes and returns the derivative in memory. SHA-256 of the resulting service is `6c43c1c7ebf2b31587ad4b54eb7aae70a272761d5c6f06fbfe05c5028dd037a4`. All nine receiver sources compiled against public SDK 36. The offline Android 16 host replay passed five closed-gate tests and eleven tests with synthetic identity and snapshot values. The latter include a renamed original for comparison, cached and fresh endpoints, token death before and during a read, destruction without unbind, and teardown while a worker is blocked in either operation.

These tests drive service callbacks and generated proxies in one JVM. They do not reproduce kernel Binder death, Android service-manager timing or a physical process kill. An unbind can arrive late. A caller may die after the final check, and an already returned result cannot be revoked. Client cancellation still needs to discard late replies. A fresh holder check, service identity and separate authorization on every call remain necessary.
