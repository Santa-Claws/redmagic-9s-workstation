# Companion Binder interfaces in the app namespace

**Experimental, disabled, host only.** This builds on the [observer experiment](play-public-observer.md). The companion's own DEX drops from 16 platform type references absent from SDK 36 to 10. The complete app still requires platform classes. No APK, privilege, package eligibility, signing decision, network connection or on-device test is part of this check.

## Replay

Use the restricted revision 6 host build, one matching companion output and a private scratch directory. Run from the repository root.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-bridge/test.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The test rebuilds the pinned observer reference including its lifecycle tests. Within the same private temporary directory it generates a second set of IPC interfaces from those exact AIDL inputs. It rewrites only the app-side interface packages and imports, using AIDL's `@Descriptor` to retain the original Binder names. Both ends target the observer revision. Its changes to registration are still incompatible with older clients. This adds no framework app-class lookup and defines no additional service. The app's Kotlin caller checks and role checks are unchanged. Interface descriptors never authenticate a caller.

The test compares all generated Java after removing the invocation header and normalizing the verified package relocation. It checks descriptors separately and rejects synthetic mutations to the observer token name, transaction number, one-way flag and owner UID encoding. The comparison covers the generated request, reply and callback paths. Java source equivalence does not exercise cross-process Binder, lazy parcel decoding, Binder death, class loaders or SELinux on Android. A same-process lookup across the two different Java interface classes can take the proxy path instead of returning a local implementation.

| App interface | Transactions | Non-SDK parcelables required |
| --- | ---: | --- |
| IClientOfGmsCore2Gca | 5 | BinderDef |
| IEmulatedSettingObserver | 1 | None |
| IGca2Gms | 3 | GmsCompatConfig |
| IGms2Gca | 22 | BinderDef and GmsCompatConfig |
| fileservice.IFileProxyService | 1 | None |

Two generated interfaces compile using only Java 17 and the SDK 36 public Android jar. The file-service method still rejects access. For the full companion the test repeats Kotlin, javac, SafeParcel generation, JarJar and D8 with platform dependencies. It verifies that all five app-side stubs and proxies are packaged, and that no private framework classes from the GmsCompat package are bundled. The five old type references removed include the two server Stub superclasses. The sixth removal replaces GmsUtils' market link helper with its explicit VIEW intent targeting the Play Store, retaining the original OS package identity check. These are temporary transformations only.

Stock Veridex reports 503 SDK links and 224 invalid links for the rebuilt sample, previously 493 and 229. The app-only DEX omits bundled dependencies, and the stock boot class path lacks the new framework types. Invalid links can also include inherited members. Neither that count nor the absence of a blocked classification establishes SDK compatibility. The type inventory compares only `android/` and `com/android/internal/` DEX descriptors with the public SDK jar. Compile-time constants, source imports, nonpublic members on public types and other namespaces need separate review.

## Remaining ten types and release blockers

- **Identity**. GmsCompat and AppInfoExt supply eligibility, build and verified package identity. Keep the disabled gates until an authenticated, user-bound minimal policy interface exists. Package-name checks alone cannot replace them.
- **Privacy policy**. GosPackageState, GosPackageState.Editor, AswBlockPlayIntegrityApi and SettingsIntents control notifications, suppression flags and a Settings action. A trusted OS component needs to own policy changes and verify the affected UID. Avoid broad package-state access or dropping the warnings.
- **Parcel format**. GmsCompatConfig, StubDef and GmsFlag carry configuration and policy. A shared, versioned data schema with bounded readers and matched type checks needs independent sender and receiver tests. Renaming classes alone cannot guarantee nested parcel compatibility.
- **Location redirection**. BinderDef includes an APK path, a class name and transaction codes. Existing GmsHooks.maybeOverrideBinder can enter GmcBinderDefs and instantiate that class through BinderDef.getInstance, including via HybridBinder. The restricted eligibility gates remain disabled. This IPC relocation does not remove that dormant loader. Before enabling any path, eliminate arbitrary APK and class selection on the receiving side and retire or redesign the optional redirection with an explicit trusted endpoint. Preserve caller checks, location permission checks and user-visible controls. Do not treat an app-local Parcelable copy or a matching descriptor as permission to load code.

The [parcel experiment](play-sdk-parcels.md) follows the location redirection path and tests rejecting the optional executable definition on both sides.
