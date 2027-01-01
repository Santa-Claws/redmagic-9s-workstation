# Install source approval and delayed AppOps notifications

**An allowed reading cannot prove uninterrupted approval.** A host replay of Android 16 showed that two package changes can produce two watcher callbacks which both see allowed. Removing the package mode and approving again can leave only one callback. The replay exercises a synthetic source. Store eligibility, permissions, consent and device behavior remain unchanged.

Run from the repository root with the frozen Lineage 23.2 checkout and its JDK 21 and Kotlin compiler. The test verifies 15 source hashes before generating temporary code. It needs no Android device, keys or APKs.

```sh
python3 -I scripts/play-merge/installer-appops/test.py "$frozen"
```

## Measured results

| Host schedule | Observation |
| --- | --- |
| All 16 combinations of allowed, ignored, errored and default at UID and package level | Both lookup branches preferred any non-default UID mode with service records present. Only effective allowed yielded trusted. A repeated write queued nothing. Returning to default pruned empty maps. |
| Missing local UID and op records, backend package allowed | The older branch returned default and the unified branch read allowed. This forces a synthetic discrepancy to check the two algorithms. It establishes neither live record loss nor the device flag. |
| Separate allowed → errored → allowed writes before dispatch, tested for both UID and package | Two cache invalidation calls and one storage kill request occurred by the end of the setters. Both delayed watcher reads returned allowed. The package handler's first stage still carried the earlier error. |
| Two opposing writes inside one synthetic package mutation | The policy listener saw both changes before publication. The backend emitted only the last value after publication. No intermediate error became current in this schedule. |
| Removing UID and package modes directly | No mode notification or cache invalidation call through the tested listener. Removing a UID denial first exposed an existing package allow in the backend. A different user's records survived. |
| Package mode removal followed by approval for the same UID | The final raw pair matched the original. Only the approval queued a mode notification. |
| Global package removal | Package entries disappeared across users. Only last-member removal cleared app-ID entries. Neither removal generated a mode notification. |
| Changing package lookup before or after the first handler step | A lookup returning −1 suppressed the second callback. A same or replacement UID was carried forward. A later lookup change left the already queued UID intact. |

## Where the ordering comes from

Paths below are relative to `frameworks/base`. The checking backend in this revision is Kotlin. In `services/permission/java/com/android/server/permission/access/`, `AccessCheckingService.kt` lines 68–72 register `appop/AppOpService.kt`. Lines 51 and 302–319 publish volatile state under the mutation lock **before** calling `onStateMutated`. The prepublication listeners in `appop/PackageAppOpPolicy.kt` lines 85–112 and `appop/AppIdAppOpPolicy.kt` lines 94–122 see individual transitions. `AppOpService.kt` lines 392–463 retain the last pending mode per key and synchronously call service listeners after publication.

`AccessPolicy.kt` lines 207–233 distinguish removal of a package from disappearance of its final app-ID member. Lines 260–273 dispatch per-user uninstall separately. The replay supplies the last-member decision and invokes the global dispatch and direct per-user removal methods. It does not simulate a complete PackageManager uninstall. In `services/core/java/com/android/server/appop/AppOpsService.java`, lines 590–595 and 1449–1462 show separate cleanup paths, including early return for absent UID state. Other reset and lifecycle paths can have their own notifications.

In that Java service, lines 1028–1047 invalidate the mode cache and post handler work. Lines 2283–2285 and 2291–2335 queue watcher delivery without a historical mode. Package lookup uses MATCH_KNOWN_PACKAGES, so removal need not yield −1. The fixture counts calls to invalidate, with no actual cache. `core/java/android/app/AppOpsManager.java` lines 8378–8382 conditionally invalidate a shared cache. That signal cannot serve as a scoped approval counter. The external source policy at lines 1219–1228 of the service uses a current check. Lines 3023–3029 select between the lookup paths.

The synchronous storage signal after writes at lines 2197 and 2490 reaches `StorageManagerService.java` lines 4990–5000. A request to kill the source after losing allowed mode provides no evidence that pending sessions were invalidated. In `packages/PackageInstaller/src/com/android/packageinstaller/v2/`, `ui/InstallLaunch.kt` lines 415–443 handle a matching change by unregistering and scheduling a relaunch after 500 ms. `model/InstallRepository.kt` lines 974–999 check the current source via noteOpNoThrow and convert default to errored. These UI paths are pinned for review and are outside this replay.

## Boundary for further work

If a future restricted installer needs a generation, record changes to both user/package and user/app-ID modes in the upcoming state under the existing mutation lock. Include removals, resets and user deletion. Publish generations together with the mode snapshot. A separate counter in `onStateMutated` already trails lock-free reads. A handler counter misses removals and can trail approval reuse. Avoid external calls under the state lock.

Tie any evidence to an independent package and user lifecycle generation, session and caller. Invalidate on replacement, uninstall, UID reuse, reboot and uncertainty. Revalidate at the final decision alongside all existing Android gates. Atomicity across services and cancellation of pending work remain unresolved. The [committed package checks](play-installer-committed.md) cover a separate identity boundary.

The replay compiles pinned source slices for mode storage, mutation, notification, ordinary setter decisions, storage kill condition and trust lookup. It substitutes deep-copy maps, users, one eligible watcher, a deterministic queue, lookup results, inactive op records and counters. It excludes foreground modes, Binder, restrictions, actual cache behavior, disk persistence, process death, live session commits and concurrent scheduling. These results describe possible orderings and cannot establish a device exposure.
