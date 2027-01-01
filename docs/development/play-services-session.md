# One-shot Android 16 connection review

[ReviewSession](../../scripts/play-merge/services-session/ReviewSession.java) owns a single explicit binding for the [private SDK review](play-services-sdk.md). It has no startup hook or default identity policy. Its target remains disabled and unexported. The caller provides a local snapshot function. A service must separately check the calling UID at each transaction. This exchange cannot approve a Google package or supply the full upstream configuration.

## Lifecycle

* Admit one attempt per loaded class on the main thread. Register a non-exported package receiver filtered to the proposed main process package, explicit service and configuration holder.
* Check the generation on a worker before binding, before the first read and after the second read. A missing, blank, changed or throwing check rejects the attempt. The [local caller comparison](play-services-owner.md) is only one part of this policy. Recent package changes can be invisible or delayed. Broadcasts provide an extra cancellation path.
* Reject local Binder objects, wrong components, repeat connections, null bindings, disconnects and death. The reader verifies the wire format on a single worker and never publishes an intermediate value.
* Use five seconds of elapsed realtime as a maximum result age. A main-thread timer can run late during sleep or a blocked looper. Recheck elapsed time before delivering any value. A synchronous call may remain blocked even after cancellation. The executor allows one running job and one queued job and discards stale work. It cannot repair a hung peer.
* Remove the timer, unbind and unregister before the single callback. [Android binding rules](https://developer.android.com/reference/android/content/Context#bindService(android.content.Intent,%20android.content.ServiceConnection,%20int)) require cleanup even when binding returns false or throws a security exception. Cleanup failure rejects the result. A successful result describes the completed read only.

## Offline replay

Run [test.py](../../scripts/play-merge/services-session/test.py) with the same nine private inputs as the [disabled SDK build](play-services-sdk.md#reproduce). The client and Owner checker compiled together against public SDK 36. D8 and TraceReferences produced a repeatable 30-class digest. The two permission strings in the generated dictionary describe configuration conditions. No app or permission grant is produced by the client build.

Nine Android 16 host tests used simulated identities, Binder endpoints and lifecycle callbacks. They covered both main packages, concurrent admissions, refused bindings, invalid components, package and holder changes, [stop and restart notifications](play-services-admission.md), remote exceptions, cleanup failures, delayed replies, timeouts and reuse. The six separate reader tests also passed after sharing the compiler. A host test cannot establish real package visibility, process identity, Android scheduling or a working Play service.
