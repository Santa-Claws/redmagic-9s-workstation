# Retiring Binder definition parcels

**Experimental, disabled, host only.** This extends the [app-local Binder experiment](play-sdk-bridge.md). The test removes the optional executable Binder override from a temporary copy of both endpoints. The client's IPC interface now compiles against SDK 36 alone. The whole companion still needs platform classes. The test checks that both package eligibility methods return false. It builds no installable APK and changes no permission or on-device policy.

## Replay

Use the pinned restricted revision 6 host input, its matching companion output and private scratch space. Run from the repository root.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-parcels/test.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The runner regenerates the observer reference, then applies the app-local bridge and parcel changes together. All generated sources live in temporary storage. The authenticated reference still contains the original definitions. The platform compilation reuses revision 6 dependency classes, so a successful run cannot prove that the entire platform builds with the old classes deleted.

## Supported reply

Both `IClientOfGmsCore2Gca` and `IGms2Gca` previously allowed the companion to supply a nullable `BinderDef`. The experiment replaces that method with `int noteBinderUse`. The only accepted return is zero, which is also the old null object marker. The framework validates the reply before remembering the interface and leaves the original Binder in place. Nonzero replies throw before decoding any object. At most 256 successful interface names are remembered per process. No lock is held over IPC, so racing acquisitions can produce duplicate notifications.

The role checks remain on both endpoints. Each note verifies the calling package before reading preferences or dispatching an existing notable-interface notification. Unavailable preferences, any stored legacy redirection key and the former Google location manager descriptor are rejected. The staged app drops the supplier, location redirection implementation, exported resolution activity and related controls. The framework drops the corresponding dynamic definition loader and restart mechanism. This sacrifices location redirection and may break location-dependent callers. It does not prevent other routes to location data or resolve the separate GmsCompatLib trust boundary.

Treat the endpoints as a coordinated source update. The names and Java types changed. Only the null reply is wire-compatible here. The prior observer changes also preclude using these interfaces with arbitrary old clients.

## Evidence and limits

* The pinned AIDL compiler generates old and new Java for both affected endpoints. After removing the invocation header the comparison permits only the expected method and reply changes. It checks the rest, including descriptors, request encoding, exception handling and transaction ordinals. The existing app-local bridge comparison still covers all five interfaces.
* A host fixture runs the pinned Android `Parcel.writeTypedObject` and `readTypedObject` method bodies with integer storage and synthetic parcelables. It checks old null to new zero and new zero to old null. The new validator rejects the presence marker without consuming a synthetic payload, and rejects other positive and negative values. The test does not exercise native Parcel storage, malformed reply lengths, trailing bytes or Binder transport.
* A Kotlin fixture runs the staged note handler with a synthetic caller verifier, preferences, executor and notification sink. It checks a wrong package, missing and stale preferences, the location descriptor, an unknown interface and a recognised notification. Android caller identity, process lifecycle and real preference storage still require separate runtime tests.
* The shared bridge helper reports the original two SDK-only interfaces. A second SDK-only javac invocation covers `IClientOfGmsCore2Gca`, `IEmulatedSettingObserver` and `IFileProxyService`. The other two interfaces still require `GmsCompatConfig`. The full host check also compiles the framework caller and staged companion, runs SafeParcel generation, relocates classes, checks for retired loader references and pins D8 and stock Veridex results.

The companion's own DEX references nine non-SDK platform types, down from ten in the app-local bridge and sixteen in the observer reference. The remaining types are `GmsCompat`, `GosPackageState` and its editor, `AppInfoExt`, `SettingsIntents`, `AswBlockPlayIntegrityApi`, `GmsCompatConfig`, `GmsFlag` and `StubDef`. Stock Veridex reports 439 SDK links and 211 invalid links. These counts include unresolved dependencies in the partial classpath. They do not establish runtime API compatibility. The next parcel boundary requires an explicit representation and validation of nested configuration data.

The [configuration experiment](play-sdk-config.md) tests a minimal SDK-only reader constrained to version metadata.
