# Store listeners and first resume

**The first Store resume would ask the restricted companion for an unsupported operation even with nothing pending.** This is a compatibility issue for a future integration. The preview still leaves `GmsCompat.maybeEnable` empty and the host verifies that the enable bit stays unset.

## Reproduce

Use the same frozen tree and disabled 1011 preview tree as [the Store manifest replay](play-sdk-store-init.md). Point `scratch` at a private temporary directory.

```sh
TMPDIR="$scratch" python3 -IB scripts/play-merge/sdk-store-startup/test.py "$frozen" "$preview_tree"
```

The [runner](../../scripts/play-merge/sdk-store-startup/test.py) pins the inputs and extracts Java methods into temporary storage. It runs on the frozen host JDK. No Google APK, service, Android runtime or real broadcast is involved.

## Startup and lifetime

Under `frameworks/base/core/java/com/android/internal/gmscompat`, `GmsHooks.java` lines 104–117 call `PlayStoreHooks.init` before connecting to the companion. Lines 66–71 of `PlayStoreHooks.java` register two distinct receiver objects. The internal receiver has two actions. The pending-action receiver listens for its class name. Both specify `RECEIVER_NOT_EXPORTED`.

The replay passed the following registration checks. Counts represent dispatcher map entries in one app context and live registrations in the simulated server.

| Condition | Local | Server |
| --- | ---: | ---: |
| Other package branch | 0 | 0 |
| Store initialization | 2 | 2 |
| Second initialization in the same context | 4 | 4 |
| Server rejects the first registration | 1 | 0 |
| Server rejects the second registration | 2 | 1 |
| Retry after the second failed | 4 | 3 |
| Server process-record cleanup after that retry | 4 | 0 |

The pinned `ContextImpl.registerReceiverInternal` obtains a dispatcher before asking the server. The fixture reproduces that ordering with the actual `LoadedApk.getReceiverDispatcher`, the export decision in `BroadcastController` and the cleanup loop in `ProcessReceiverRecord`. Keeping the synthetic local map alive after server cleanup makes the two lifetimes observable. A dead Android process loses its memory. This test does not establish a leak across process death.

The pending event targets the context package. For synthetic ordinary Owner callers the extracted `ActivityManager.checkComponentPermission` accepted the owning UID and rejected a different UID on both private records. An exported positive control accepted the other UID. This exercises the component decision that `BroadcastSkipPolicy` invokes. Actual delivery, sticky and protected broadcasts, platform senders, shared UIDs and other users remain outside the fixture. A same-UID decision does not authenticate a particular process.

## First resume

The pinned preview's `android/app/Application.java` constructor registers `GmcActivityUtils.INSTANCE` when compatibility is enabled. Its lifecycle dispatch invokes `util/GmcActivityUtils.onActivityResumed`, then `PlayStoreHooks.onActivityResumed`. Independently, the pending listener runs the same query when an activity is visible. The first path needs no broadcast.

* Callback registration off produced zero queries. The synthetic Store callback and a visible pending event each reached 1011 transaction 4, `maybeGetPlayStorePendingUserActionIntent`. The hidden or paused event returned without querying.
* The [restricted endpoint](../../scripts/play-merge/services-sdk/GmsCompatService.java) calls [Request.shape](../../scripts/play-merge/services-sdk/Request.java) before role checks. Shape validation admitted 1 and 14 and rejected 3 and 4. This result grants no role or access.
* With a direct Java call to the actual shape check, both queries propagated `SecurityException` through `SynchronousServiceBinding.callOrExit`. The extracted call released its synthetic service reference on each failure. A separate null-result control returned normally. No activity was started.

The [host fixture](../../scripts/play-merge/sdk-store-startup/Harness.java.in) supplies role and callback booleans, collections, activity objects, a fake service reference and a synthetic parcel shape. It shortens the lifecycle callback class reference for the host compiler. It checks the [1011 method order](play-services-contract.md) without joining incompatible wire formats. It does not perform IPC, exercise an actual Store launch or establish how a remote failure would surface on the phone.

For a future read-only pilot, keep Store-specific resume queries and pending-action listeners out of the startup path together. Leave install requests and confirmation handling closed. If those listeners are needed later, validate the complete consent flow first, retain receiver handles for rollback, register once per process and release registrations on failed startup. A blind retry can multiply delivery. No framework or service change is made here.
