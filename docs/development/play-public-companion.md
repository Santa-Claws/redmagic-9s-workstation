# Public API experiment for the disabled Play companion

**Status — host tests only.** Stock Android consent remains mandatory. The test adapter validates installer sessions but cannot prove the system installer has privileged status through public API 36. It always returns a null confirmation, never launches an activity and rejects uninstall actions. This leaves Play installations unavailable through the adapter. No manifest, signing, permission, hidden API policy or device changes are part of this experiment.

## Reproduce

Use the trusted frozen tree, matching stock output and directory for restricted preview 6 with `inventory.json` and `tree/`. Run from the repo root with a private scratch directory.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/public-companion/check.py \
    "$FROZEN" "$STOCK_OUT" "$PREVIEW6"
```

The check pins the revision 6 inventory, five edited source inputs and selected Android and toolchain artifacts. A revision 5 input was rejected. The generated files stay in temporary storage. The Python helper `generate(preview, dest)` accepts two Path objects and requires a nonexistent destination. It emits six files for the companion's `src/app/grapheneos/gmscompat/` directory in an isolated test copy. Do not copy them onto a running system.

The standalone check compiles StorePrompt and PublicApis against SDK 36 public android.jar with Kotlin stdlib. Java uses the SDK boot class path at source level 8 and emits three obsolete-option warnings on JDK 21. Test code runs only the extracted policy on synthetic values. D8 excludes that runner. Veridex checks the resulting DEX against stock boot inputs at target 36. All eight SessionInfo calls resolve to public getters. The subset had 49 directly public links and no restricted links. Of 16 stock misses, eight matched inherited public members and eight belonged to Kotlin, absent from the boot stubs. No Android or internal platform type ID in this sample was missing from the SDK jar. This result cannot establish runtime Binder identity, PackageInstaller behavior or app visibility.

## Changes and limits

- StorePrompt retains the reviewed session predicate, checks caller UID and sole package ownership on delivery, requests the current session and calls explicit getters even when platform stubs expose fields. Tests cover ordinary and pre-approval paths, mismatched ID, user, owner, package, target, malformed claims, invalid commit states, installer privilege denial and unsupported actions. Actual Intent parsing and handler resolution need Android runtime tests.
- The three input action strings match this build's private PackageInstaller constants. They are accepted only as input labels and are outside the public SDK contract. No caller-supplied Intent is forwarded. Public FLAG_SYSTEM matches the stock system-app bit. It cannot establish the separate privileged-app bit. The adapter supplies no affirmative privileged indication and has a second unconditional refusal at handoff. It preserves the outer RPC's obligation to authenticate the Store role and signing identity.
- Uninstall requires a typed non-public completion callback. No callback can enter the adapter. Further work should investigate the real PackageInstaller session owner's system-delivered pending-user-action flow, retaining ownership checks and Android's confirmation UI. Do not approximate privilege with package name, signature, path or permission checks alone.
- PersistentFgService posts through a Handler on the context main looper. GmsCompatConfigParser reads the app's own PackageInfo long version after checking package and UID, failing if it cannot establish identity. BinderDefs and NotableInterface log the numeric process state. These four call sites were compiled separately in the larger host probe with framework dependencies. Other platform-only dependencies remain.

## Larger companion samples

The companion scan excludes GmsCompatLib, covered in the [separate hidden API review](play-hidden-api.md). For a retained matching test jar after relocation, use the following command with the corresponding revision directory. This optional comparison checks pinned compiled classes and DEX results. It does not rebuild the complete app or dependencies.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/hidden-check/companion.py \
    "$FROZEN" "$STOCK_OUT" "$PREVIEW" "$RELOCATED_JAR"
```

The host samples used the existing companion Java, AIDL and resource outputs with Kotlin recompiled from the preview. The revision 6 experiment additionally recompiled the adapted Java files, relocated the resulting classes and ran D8 with minimum API 36. Both scans compare platform type IDs against public SDK 36 and distinguish stock SDK flags without a public-api tag. The revision 6 scanner pins the inventory and adapted classes. Use the standalone check above to validate source inputs.

| Sample | Blocked | Target-limited | Unsupported | SDK flag without public tag | Stock misses | Missing platform types |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Revision 5 | 15 | 5 | 2 | 2 | 233 | 23 |
| Revision 5 omitting both Binder endpoint classes and nested classes | 11 | 5 | 2 | 2 | 217 | 16 |
| Revision 6 with public subset | 11 | 0 | 2 | 1 | 233 | 22 |
| Same, omitting the unused TempServiceBinding class | 7 | 0 | 2 | 1 | 231 | 18 |

Omitting endpoint classes measures attribution only. It leaves dangling singleton references. The larger samples omit bundled dependencies such as AndroidX and Kotlin. Stock misses also include candidate-only types and inherited descriptors. A count of references does not measure runtime reachability.

The final sample still links four blocked credential-provider methods, Context.getUser, IContentObserver.onChangeEtc and LocationResult.map. Context.getUserId and SystemClock.elapsedRealtimeClock remain unsupported. UserHandle.getIdentifier has an SDK flag but lacks the public tag. The excluded TempServiceBinding accounted for four blocked links through AndroidFuture, BackgroundThread and PowerExemptionManager. Revision 6 had removed its caller. Confirm the complete source and resource dependency graph before dropping it.

Keep the companion disabled. Separate user identity, credential discovery, settings observation and location processing into narrowly scoped tasks. Verify permission checks and consent through real Android instrumentation before considering any privileged integration. Do not add a global hidden API exemption.
## Revision 6 full companion source experiment

Run after the restricted host compile, using its overlay, framework classes and sole companion output. Use a fresh private scratch directory. The inputs stay read-only. The rebuilt module, class files and DEX live only in temporary storage.

```sh
set -eu
tools=scripts/play-merge/public-companion
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB "$tools/check.py" "$FROZEN" "$STOCK_OUT" "$BUILD/overlay"
TMPDIR="$SCRATCH" python3 -IB "$tools/full.py" "$FROZEN" "$STOCK_OUT" "$BUILD/overlay" "$BUILD" "$1"
```

The source transform pins the complete disabled revision 6 app, preserves its manifest and verifies the transformed module. The compiler uses the restricted generated sources with tool paths normalized in AIDL comments. The check pins the framework classes, generated inputs, class inventory, D8 output and Veridex report. It rebuilds 27 Kotlin and 63 Java inputs including generated code, runs the SafeParcel processor and relocates the resulting 200 app classes. GmsCompatLib and bundled dependency bytecode stay outside this DEX. There is no APK signing, app installation or runtime exercise.

The target 36 stock scan found 491 direct public references and zero direct references classified as blocked, target-limited or unsupported. The 227 unresolved links break down as follows.

| Classification | References |
| --- | ---: |
| Exact member in candidate framework classes | 42 |
| Candidate member under a known parent descriptor | 1 |
| Public member under a known parent descriptor | 22 |
| Kotlin, AndroidX, SettingsLib and Material namespaces outside the scan | 162 |

The classifier checks specific parent descriptors against the public flags and candidate member lists. Namespace attribution leaves the 162 dependency references unverified. Sixteen platform types in the DEX are missing from the public SDK 36 jar. Fifteen have owners in the candidate framework member inventory. The remaining type is android.database.IContentObserver in Binder signatures. Candidate members may still be restricted by the final platform hidden API rules. The module still depends on platform APIs and remains disabled.

### Behavior and trust boundaries

- The experiment drops TempServiceBinding after checking the remaining application source for references. It keeps the StorePrompt refusal above. It preserves per-call role checks and shared preference quotas. No additional permissions or global hidden API exemptions are introduced.
- User-specific package state uses the current process user handle. Package eligibility reads ApplicationInfo from the app user's PackageManager and retains the restricted GmsCompat gate. UserManager identifies the system user for reminders. No cross-user operation is enabled.
- The authenticated one-way credential reminder explicitly reports unsupported locally. It cannot discover credential providers. The non-exported pending action receiver requires typed notification IDs and validates preference or package-state fields before edits. The scalar coarse-location implementation uses elapsed realtime. The unused batched LocationResult overload is omitted.
- Observer registration validates the caller and requested setting, then throws SecurityException. Removal verifies the caller and also rejects the request. No callback is retained or invoked. The framework GmsCompatApp client catches RemoteException and would interpret a normal return as success. A security exception could terminate a caller. Redesign or disable both client paths, remove the hidden observer type from both ends of the AIDL contract, regenerate bindings and test rejection with real Binder identities. Never fall through to observing actual system settings.

The original host RPC and settings tests exercise the restricted baseline before this transform. They cannot establish runtime caller checks or compatibility for this experiment. Further verification requires dependency-inclusive DEX and platform hidden API generation, then controlled Android tests for consent, identity, package visibility, denied observers and storage behavior.

The [observer experiment](play-public-observer.md) tests a separate callback in the host compiler after this negative control. Both remain disabled.
