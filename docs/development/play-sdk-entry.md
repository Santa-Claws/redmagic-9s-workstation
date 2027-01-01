# Android 16 startup insertion check

This host-only check tests a possible insertion point in the frozen Lineage framework. **The compiler discards both the call and its body.** No code runs on app launch. The experiment creates no provider, callback, policy, permission, installation artifact or switch to enable the hook.

## Reproduce

Use the [v179 startup inputs](play-sdk-startup.md) and a private, empty, mode 0700 scratch directory. Run from the repository root.

```sh
python3 -IB scripts/play-merge/sdk-entry/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The [runner](../../scripts/play-merge/sdk-entry/run.py) first rebuilds the authenticated v179 dictionary and both sides of the IPC contract. The framework comparison uses stock jars, the legacy core platform stubs, Java 21 and freshly generated platform sources. It never uses the joint build's class files as a replacement framework.

## Checks

* In a private copy of `frameworks/base/core/java/android/app/ActivityThread.java`, two comment lines immediately before `makeApplicationInner` in `handleBindApplication` become a constant-false call. This preserves the original line numbers. The hidden [entry](../../scripts/play-merge/sdk-entry/StartupEntry.java.in) type-checks `connect` and `Caps.decode` behind its own constant-false branch. Changing the called method to a nonexistent one must fail compilation.
* Both the pristine recompile and candidate match all 34 original class files from Soong's `javac/framework.jar1` byte for byte, including nested classes, signatures, exception tables and debug metadata. None references the bridge. Both startup methods disassemble to a single return. The preflight class contains no lookup or bridge references.
* The 34-class subsets produce identical 177,456-byte DEX payloads under the pinned D8 release settings for API 36. A separate D8 run includes all 58 inputs and checks for the added descriptors. The 22 contract and dictionary classes plus the preflight and entry are new and therefore change the combined output.

## Local eligibility before any exchange

The [preflight](../../scripts/play-merge/sdk-entry/StartupClient.java.in) models only the synthetic independent-signer startup client at version 1. There are no enrolled signers. The source explicitly passes a null pin set, which fails the installed identity check even on otherwise matching inputs.

1. The discarded branch requires the current non-system thread's bound data and the same loaded package as the context, before the initial application is assigned. It supplies the process UID, process name, context user, package and application metadata to the local check. The raw Android application UID interval is restricted to user 0. Secondary processes, SDK sandboxes, instrumentation, backup, debugging, persistent processes and abnormal package flags are excluded.
2. Only after that local check would it read the Owner's package and UID peers. It requires the single expected package, no shared UID, the same APK location, no splits, matching metadata and exactly the expected two distinct SHA-256 certificate digests in order. The current signer must match the last digest independently. The checks precede the disabled v179 call.

[Host checks](../../scripts/play-merge/sdk-entry/Checks.java.in) run the compiled predicates against the candidate's actual Android 16 `ActivityThread.AppBindData` and stock framework `ApplicationInfo`, `PackageInfo`, `SigningInfo` and `Signature`. A test-only uptime clock accommodates the native clock call in the application metadata constructor. All values, including opaque signer bytes, are synthetic. One matching fixture passes and 64 variations fail closed. Refusals include mismatched process and package names, different users, isolated and system UIDs, stale version or source, shared UID, missing or unexpected signer history, multiple signers and mismatched current signer.

The context, thread identity and package manager calls are compile-checked only. The host supplies their modeled results to the predicates. Process name is set from the same bind data (`ActivityThread.java` lines 7844–7868), and `ContextImpl.getApplicationInfo()` reads the loaded package. These observations can agree by construction. Neither the metadata comparisons nor separate package lookups prove immutable APK bytes, validate APK signatures, prevent replacement races or authenticate a caller to a remote service.

## Boundaries

This is an isolated compiler and linkage check. It does not establish boot class path compatibility, hidden API flags, Soong packaging, ART verification, bootability, Binder behavior or real Play functionality. The exact comparison targets the compiler shard before later framework processing. An app bundling the same class names could resolve platform classes first on a modified build.

The selected line precedes app attachment, provider setup and application creation callbacks. Earlier class loading and `AppComponentFactory` may already have run. Disk writes are temporarily allowed there. Introducing live IPC would require a separate design to avoid blocking the main thread or reentering startup. The two null arguments deliberately supply no endpoint or callback. Synthetic signer histories establish no trust in actual publishers. Real discovery, caller and endpoint trust, consent, replacement and revocation, Core-specific startup and any use of the decoded data remain unresolved.
