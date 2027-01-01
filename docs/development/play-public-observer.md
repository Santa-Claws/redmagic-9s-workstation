# Emulated settings observer experiment

**Disabled, host only.** This isolated extension of the [public companion experiment](play-public-companion.md) replaces the private Android database observer in both matching endpoints. It leaves the original source tree, manifest, package eligibility, null signing pins, permissions and installation state alone. There is no device result.

## Reproduce

Use the restricted revision 6 build directory and its only companion output. Run from the repo root with a private scratch directory. The helper reads the frozen tree and host artifacts and disposes of its own generated sources and bytecode.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/public-observer/run.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The test uses the pinned stock AIDL compiler and Java 17. It compiles the entire new one-way callback against Android's public SDK 36. It also regenerates IGms2Gca and compiles the changed ContentResolver, GmsCompatApp, GmsCompatLib and private adapter against matching platform classes. The Kotlin and Java companion rebuild includes SafeParcel generation, relocation and D8. Both endpoints require a coordinated build. The changed registration result and token descriptors are incompatible with the original wire contract.

## Boundary

- Only exact emulated global and secure keys are supported. Recognized stock keys and other providers keep ordinary Android handling. For an enabled compatibility process, malformed keys, namespace roots, unsupported users and failed emulated registrations are consumed without forwarding to real settings. Descendant subscriptions are unavailable. The resolver's return flag means the request was intercepted. Binder registration has a separate success result.
- A private framework adapter associates one fresh token with one local observer and canonical URI. It uses object identity, supports up to 64 paths per observer and bounds pending and active registrations together at 128 per process. The companion retains its five-owner limit, per-owner private storage, write quotas and original role and key checks. It accepts at most 128 tokens per owner. Each token binds one exact path and the registering UID. Reusing the same token for another path or UID within that owner fails.
- The dedicated one-way method carries only the authenticated owner's UID. No key, value, URI, user handle, intent, account access or arbitrary method selection crosses the callback. The receiving process checks eligibility and that the UID matches its own, captures the Binder caller, then clears incoming identity. It reuses the existing two-package trust checks and requires that caller to be the exact verified companion UID. It dispatches the local URI through ContentObserver under its own identity, restoring Binder identity even after failure.
- Registration failures, lost replies and concurrent cancellation trigger best-effort cleanup. Unregistration clears local strong references before outgoing calls. It also allows stock release of any separate ordinary subscription belonging to the same observer. A failed remote detach can leave a dead subscription slot until token death. Stale callback objects cannot deliver to a new registration. Already-dispatched work, including queued handler callbacks, can still run.
- A failed death link rejects the registration. Token death removes only the identical subscription. Notifications run outside the storage and registration locks. Dead recipients are removed, while a transient exception does not abort unrelated deliveries. The existing global companion-death policy still exits the compatibility client process. This experiment does not implement service restart or resubscription.

## Host evidence and limits

The rebuilt companion DEX has no android.database.IContentObserver type. The dedicated interface compiles with public SDK methods but lives in the internal framework namespace. Sixteen platform types remain outside SDK 36. The pinned stock Veridex run reports 493 direct public links and 229 unresolved descriptors. Two additional unresolved references are the new callback method and inherited IInterface.asBinder under the callback type. The stock boot classpath lacks the new interface. The scan excludes bundled dependency DEX and cannot determine final platform hidden API enforcement.

The Java fixture runs the adapter, the caller methods and the registration and teardown bodies extracted from the actual resolver. It exercises mixed ordinary and emulated subscriptions, duplicate suppression, wrong caller and owner IDs, disabled state, exceptions, lost replies, reentrant cancellation and stale delivery. A separate fixture exercises the modified trust predicate with absent and synthetic signer pins. The Kotlin fixture runs the actual role and setting predicates, owner registry, guarded RPC bodies and storage and subscription code. It checks owner separation, role denial, UID changes, quotas, failed links, reentrant removal, stale death, callback faults and death cleanup. Binder, identity switching, Android services, URI handling and storage are simulated for these executable tests.

A caller can supply a Binder token. Public Binder APIs here do not establish which process hosts an arbitrary submitted token. The trusted adapter rejects misdirected notifications, but a deliberately substituted receiver could observe timing and owner UID. Before any enablement, evaluate token forwarding and cross-process identity on a controlled Android build. Also test actual process death, callback cancellation races, package replacement, eligibility changes, permissions, unsupported URI behavior and hidden API enforcement. Do not grant an exemption to make this prototype load.

The [app-local Binder experiment](play-sdk-bridge.md) checks the five IPC contracts and the SDK surface after this callback change. The token-ownership limitation remains.
