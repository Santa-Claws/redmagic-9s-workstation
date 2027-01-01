# Service startup parcels on Android 16

**Host only.** Eight API 36 tests passed. A 1009 caller successfully invoked a 1011 method with the wrong request shape. A successful config read cannot identify the protocol generation.

The [public SDK experiment](play-services-sdk.md) gives the reduced protocol separate descriptors and rejects surplus arguments on code 14.

## Observed behavior

| Call | Result with the generated Android 16 proxy and stub |
| --- | --- |
| 1009 main codes 1 and 2 | Both returned the v179 projection. The receiver recovered the callback Binder. The optional Core file proxy was null. |
| 1011 main code 1 | Both strings arrived in order. The receiver got the same synthetic process Binder. Appending an integer to a valid request caused `BadParcelableException`. |
| Main code 14 | Matching versions returned the projection. A 1009 `requestConfigUpdate("old")` also reached the 1011 `getConfig()` handler. The reply decoded successfully with unread request bytes. |
| Main code 3 on 1009 and 2 on 1011 | Each matched its own BinderDef lookup. Appending an integer to the 1011 lookup caused `BadParcelableException`. |
| Client code 1 | Both mixed directions returned the expected BinderDef or null. |
| 1011 main invalid requests | Code 21 returned false. Using the client descriptor for code 14 threw `SecurityException`. Neither wrote a reply. |

The generated 1011 stub enforces the descriptor but skips `enforceNoDataAvail()` for zero-argument code 14. A future receiver should select the reviewed [generation](play-process-generation.md) before binding and validate caller identity independently. If supporting code 14, validate the interface token and exact end of request before dispatch. Do not retry another protocol on decode failure or use Binder identity as proof of the caller UID.

## Payloads

The [1009 donor](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/gmscompat/GmsCompatConfig.java) and [1011 reference](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatConfig.java) have identical GmsCompatConfig, GmsFlag and StubDef source bytes. The returned typed object contains a presence marker, then version, flag maps, GServices map, stubs, both version ceilings, default flag patterns, self-permission mappings, broker sets and component settings. A bare constructor leaves `gservicesFlags` null and writing throws `NullPointerException`. Initialize an empty map in synthetic fixtures.

The test reuses the [reviewed v179 projection](play-sdk-transport-state.md) with 33 flags and two strings. Re-encoding each returned copy matched the host serialization. An additional synthetic record covers nested stubs, broker sets and self-permission mappings. The process-local permission cache remains null in this disabled reader. Never publish that copy to a live process. The test neither applies policy nor exercises any permission exception.

[Old](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/android/os/BinderDef.java) and [new](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/android/os/BinderDef.java) BinderDef match after removing hide metadata. The parcel carries interface name, APK path, class name and transaction code array. Null definition, null array (all codes), empty array and explicit codes remain distinct. This test never instantiates a supplied class. Keep the [downstream null-only policy](play-sdk-parcels.md).

## Reproduce

Generate both sets of Java with [services-contract](play-services-contract.md). Set `AIDL_GEN` to its private `gen` directory. Use an empty private `CACHE` for the one-time eight-file source fetch. `DELIVERY` contains the previously authenticated `170` and `179` text files from [sdk-delivery](../../scripts/play-merge/sdk-delivery/check.py). This replay pins both hashes and reruns dictionary checks. It does not reassess catalog freshness. Use the existing [host dependencies](../../scripts/android-lab/) and separate private scratch.

```sh
runner=scripts/play-merge/services-parcels/test.py
python3 -IB "$runner" "$CACHE" --fetch
python3 -IB "$runner" "$CACHE" "$AIDL_GEN" "$DELIVERY" "$FROZEN" "$HOST_DEPS" "$SCRATCH"
```

The second command is offline. The [runner](../../scripts/play-merge/services-parcels/test.py) pins generated Java after excluding its local invocation header. It renames the two colliding 1009 Java interfaces while retaining literal descriptors. It compiles one shared parcel implementation after proving source equivalence. The [fixture](../../scripts/play-merge/services-parcels/ServicesTest.java.in) forces generated proxies by suppressing local interface lookup. Stub handlers, process context and data are synthetic. Robolectric simulates native Parcel storage and Binder calls in one process. These results cannot establish native byte layout, remote identity or death handling, companion trust, config safety or release eligibility.
